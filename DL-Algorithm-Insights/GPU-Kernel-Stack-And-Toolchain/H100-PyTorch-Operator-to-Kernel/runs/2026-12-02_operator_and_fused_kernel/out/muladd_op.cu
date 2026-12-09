
#include <torch/all.h>
#include <torch/library.h>
#include <ATen/cuda/CUDAContext.h>

// kernel: runs on the GPU, one thread per number
__global__ void muladd_kernel(int64_t numel, const float* a, const float* b, float c, float* result) {
  int64_t idx = (int64_t)blockIdx.x * blockDim.x + threadIdx.x;
  if (idx < numel) result[idx] = a[idx] * b[idx] + c;
}

// entry: runs on the CPU, checks, allocates the output, sets grid and block, launches the kernel
at::Tensor mymuladd_cuda(const at::Tensor& a, const at::Tensor& b, double c) {
  TORCH_CHECK(a.sizes() == b.sizes(), "a and b must have the same shape");
  TORCH_CHECK(a.dtype() == at::kFloat && b.dtype() == at::kFloat, "float32 only");
  at::Tensor a_c = a.contiguous();
  at::Tensor b_c = b.contiguous();
  at::Tensor result = at::empty(a_c.sizes(), a_c.options());
  int64_t numel = a_c.numel();
  int threads = 256;
  int64_t blocks = (numel + threads - 1) / threads;
  cudaStream_t stream = at::cuda::getCurrentCUDAStream();
  muladd_kernel<<<blocks, threads, 0, stream>>>(numel, a_c.data_ptr<float>(), b_c.data_ptr<float>(), (float)c,
                                                result.data_ptr<float>());
  return result;
}

// registration: the name demo::mymuladd, and which entry to use on CUDA devices
TORCH_LIBRARY(demo, m) {
  m.def("mymuladd(Tensor a, Tensor b, float c) -> Tensor");
}
TORCH_LIBRARY_IMPL(demo, CUDA, m) {
  m.impl("mymuladd", &mymuladd_cuda);
}
