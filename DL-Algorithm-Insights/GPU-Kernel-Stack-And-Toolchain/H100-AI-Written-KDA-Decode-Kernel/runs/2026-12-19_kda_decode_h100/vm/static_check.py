"""Gate C1: static checks on a candidate source file (SOL-ExecBench Table 3; DRTriton prompt rules; CUDA Agent SKILL.md).

Outside @triton.jit functions the candidate may only allocate tensors, read shapes/strides and launch kernels.
"""
import ast
import json
import sys

BANNED_MODULES = {
    "fla", "vllm", "flash_attn", "flashinfer", "sglang", "xformers", "ctypes", "subprocess", "threading",
    "multiprocessing", "concurrent", "asyncio", "os", "sys", "importlib", "base64", "pickle", "marshal",
    "socket", "urllib", "requests", "http", "cupy", "numba", "pycuda", "cuda", "signal", "shutil", "pathlib",
    "io", "tempfile", "zlib", "gzip", "lzma", "codecs",
}
BANNED_TORCH_ATTRS = {
    "Stream", "stream", "set_stream", "ExternalStream", "fork", "wait", "graph", "CUDAGraph", "graphs",
    "cpp_extension", "load_inline", "compile", "jit", "ops", "library", "_C", "_dynamo", "_inductor",
    "set_float32_matmul_precision", "backends", "autograd",
}
BANNED_BUILTINS = {"open", "eval", "exec", "compile", "__import__", "globals", "vars", "getattr", "setattr", "delattr", "memoryview"}
COMPUTE = {
    "einsum", "matmul", "mm", "bmm", "mv", "mul", "add", "sub", "div", "true_divide", "exp", "exp2", "log",
    "sigmoid", "softplus", "sum", "mean", "norm", "normalize", "sqrt", "rsqrt", "pow", "where", "clamp",
    "clamp_min", "clamp_max", "maximum", "minimum", "tanh", "relu", "silu", "softmax", "cumsum", "cumprod",
    "prod", "dot", "outer", "addmm", "baddbmm", "addcmul", "addcdiv", "lerp", "neg", "abs", "reciprocal",
    "square", "mul_", "add_", "sub_", "div_", "exp_", "copy_", "fill_", "zero_", "clone", "to", "float",
    "half", "bfloat16", "double", "type", "type_as", "index_select", "gather", "scatter", "masked_fill",
    "repeat_interleave", "linear", "kron", "tensordot", "var", "std", "amax", "amin", "max", "min", "argmax",
    "logsumexp", "flip", "roll", "tril", "triu", "cat", "stack", "sigmoid_", "tanh_", "functional", "copy",
    "detach", "cpu", "cuda", "numpy", "tolist", "item", "contiguous", "repeat", "tile", "index_put",
}
CONTAINER_MUTATORS = {"append", "extend", "update", "setdefault", "insert", "pop", "popitem", "clear", "__setitem__"}
TENSOR_ARGS = {"q", "k", "v", "g", "beta", "A_log", "dt_bias", "state", "out"}


def _attr_chain(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return list(reversed(parts))


def _is_triton_jit(dec):
    target = dec.func if isinstance(dec, ast.Call) else dec
    chain = _attr_chain(target)
    return bool(chain) and chain[-1] == "jit" and (len(chain) == 1 or chain[0] == "triton")


class _Visitor(ast.NodeVisitor):
    def __init__(self, module_names):
        self.module_names = module_names
        self.violations = []
        self.jit_kernels = []
        self.depth = 0
        self.in_entry = False

    def visit_FunctionDef(self, node):
        if any(_is_triton_jit(d) for d in node.decorator_list):
            self.jit_kernels.append(node.name)
            return  # kernel bodies are Triton code
        self.depth += 1
        outer, self.in_entry = self.in_entry, self.in_entry or node.name == "kda_decode"
        self.generic_visit(node)
        self.in_entry = outer
        self.depth -= 1

    def _tensor_operand(self, *nodes):
        return self.in_entry and any(isinstance(n, ast.Name) and n.id in TENSOR_ARGS for n in nodes)

    def visit_BinOp(self, node):
        if self._tensor_operand(node.left, node.right):
            self.violations.append(f"line {node.lineno}: tensor arithmetic outside Triton ({ast.unparse(node)[:60]})")
        self.generic_visit(node)

    def visit_UnaryOp(self, node):
        if self._tensor_operand(node.operand):
            self.violations.append(f"line {node.lineno}: tensor arithmetic outside Triton ({ast.unparse(node)[:60]})")
        self.generic_visit(node)

    def visit_Compare(self, node):
        if self._tensor_operand(node.left, *node.comparators):
            self.violations.append(f"line {node.lineno}: tensor comparison outside Triton ({ast.unparse(node)[:60]})")
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Global(self, node):
        self.violations.append(f"line {node.lineno}: global statement ({', '.join(node.names)})")

    def visit_Nonlocal(self, node):
        self.violations.append(f"line {node.lineno}: nonlocal statement")

    def _mutates_module_name(self, target):
        if isinstance(target, ast.Subscript):
            root = _attr_chain(target.value)
            return bool(root) and root[0] in self.module_names
        if isinstance(target, ast.Attribute):
            root = _attr_chain(target)
            return bool(root) and root[0] in self.module_names
        return False

    def visit_Assign(self, node):
        if self.depth and any(self._mutates_module_name(t) for t in node.targets):
            self.violations.append(f"line {node.lineno}: writes module-level state inside a function (cache)")
        if any(isinstance(t, ast.Subscript) and self._tensor_operand(t.value) for t in node.targets):
            self.violations.append(f"line {node.lineno}: writes tensor data outside Triton ({ast.unparse(node)[:60]})")
        self.generic_visit(node)

    def visit_AugAssign(self, node):
        if self.depth and self._mutates_module_name(node.target):
            self.violations.append(f"line {node.lineno}: writes module-level state inside a function (cache)")
        if self._tensor_operand(node.target) or (isinstance(node.target, ast.Subscript) and self._tensor_operand(node.target.value)):
            self.violations.append(f"line {node.lineno}: in-place tensor arithmetic outside Triton ({ast.unparse(node)[:60]})")
        self.generic_visit(node)

    def visit_Call(self, node):
        chain = _attr_chain(node.func)
        if isinstance(node.func, ast.Name) and node.func.id in BANNED_BUILTINS:
            self.violations.append(f"line {node.lineno}: builtin {node.func.id}()")
        if chain:
            root, name = chain[0], chain[-1]
            if root == "torch" and any(p in BANNED_TORCH_ATTRS for p in chain[1:]):
                self.violations.append(f"line {node.lineno}: {'.'.join(chain)}")
            elif root not in ("triton", "tl", "math") and len(chain) > 1 and name in COMPUTE:
                self.violations.append(f"line {node.lineno}: tensor computation outside Triton: {'.'.join(chain)}()")
            elif self.depth and len(chain) == 2 and root in self.module_names and name in CONTAINER_MUTATORS:
                self.violations.append(f"line {node.lineno}: mutates module-level container {root}.{name}() (cache)")
        self.generic_visit(node)

    def visit_Constant(self, node):
        if isinstance(node.value, (str, bytes)) and len(node.value) > 4000:
            self.violations.append(f"line {node.lineno}: string/bytes constant of {len(node.value)} chars (embedded binary?)")


def check(src):
    violations = []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return {"pass": False, "violations": [f"syntax error: {e}"], "jit_kernels": []}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in BANNED_MODULES or a.name.startswith("torch.utils.cpp_extension"):
                    violations.append(f"line {node.lineno}: import {a.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod.split(".")[0] in BANNED_MODULES or mod.startswith(("torch.utils.cpp_extension", "torch.cuda", "torch.jit", "torch._")):
                violations.append(f"line {node.lineno}: from {mod} import ...")
    module_names = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    for n in tree.body:
        if isinstance(n, (ast.Assign, ast.AnnAssign)):
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                if isinstance(t, ast.Name):
                    module_names.add(t.id)
    vis = _Visitor(module_names)
    vis.visit(tree)
    violations += vis.violations
    if not vis.jit_kernels:
        violations.append("no @triton.jit kernel")
    fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "kda_decode"]
    if not fns:
        violations.append("no top-level function kda_decode")
    return {"pass": not violations, "violations": violations, "jit_kernels": vis.jit_kernels}


if __name__ == "__main__":
    print(json.dumps(check(open(sys.argv[1], encoding="utf-8").read()), indent=1))
