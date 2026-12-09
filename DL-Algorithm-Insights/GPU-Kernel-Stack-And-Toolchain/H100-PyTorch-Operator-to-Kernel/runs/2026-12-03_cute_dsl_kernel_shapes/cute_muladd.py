"""y = x * w + 2, the model of the last episode, as a CuTe DSL kernel (nvidia-cutlass-dsl 4.9.0).

Written after NVIDIA's tutorial cute/notebooks/elementwise_add.ipynb (tag v4.9.0, copy in 参考/):
  muladd_kernel  @cute.kernel  what one GPU thread does
  muladd         @cute.jit     the entry, on the CPU: cuts the data into pieces, picks grid and block, launches
The shape is two compile-time knobs: per_thread (numbers per thread) and threads (threads per block).
muladd_loop runs the same work on a fixed number of blocks; each thread then walks over several pieces.
"""
import cutlass
import cutlass.cute as cute


@cute.kernel
def muladd_kernel(gX: cute.Tensor, gW: cute.Tensor, gY: cute.Tensor):
    tidx, _, _ = cute.arch.thread_idx()
    bidx, _, _ = cute.arch.block_idx()
    bdim, _, _ = cute.arch.block_dim()
    i = bidx * bdim + tidx              # the piece this thread takes
    rows, cols = gX.shape[1]            # pieces per row and how many rows
    piece = (None, (i // cols, i % cols))
    x = gX[piece].load()                # per_thread numbers in one go
    w = gW[piece].load()
    gY[piece] = x * w + 2.0


@cute.jit
def muladd(mX: cute.Tensor, mW: cute.Tensor, mY: cute.Tensor,
           per_thread: cutlass.Constexpr = 4, threads: cutlass.Constexpr = 256):
    gX = cute.zipped_divide(mX, (1, per_thread))   # ((1, per_thread), (rows, cols))
    gW = cute.zipped_divide(mW, (1, per_thread))
    gY = cute.zipped_divide(mY, (1, per_thread))
    muladd_kernel(gX, gW, gY).launch(
        grid=(cute.size(gY, mode=[1]) // threads, 1, 1),
        block=(threads, 1, 1),
    )


@cute.kernel
def muladd_loop_kernel(gX: cute.Tensor, gW: cute.Tensor, gY: cute.Tensor):
    tidx, _, _ = cute.arch.thread_idx()
    bidx, _, _ = cute.arch.block_idx()
    bdim, _, _ = cute.arch.block_dim()
    gdim, _, _ = cute.arch.grid_dim()
    rows, cols = gX.shape[1]
    for i in cutlass.range(bidx * bdim + tidx, rows * cols, gdim * bdim):
        piece = (None, (i // cols, i % cols))
        gY[piece] = gX[piece].load() * gW[piece].load() + 2.0


@cute.jit
def muladd_loop(mX: cute.Tensor, mW: cute.Tensor, mY: cute.Tensor,
                per_thread: cutlass.Constexpr = 4, threads: cutlass.Constexpr = 256,
                blocks: cutlass.Constexpr = 132):
    gX = cute.zipped_divide(mX, (1, per_thread))
    gW = cute.zipped_divide(mW, (1, per_thread))
    gY = cute.zipped_divide(mY, (1, per_thread))
    muladd_loop_kernel(gX, gW, gY).launch(grid=(blocks, 1, 1), block=(threads, 1, 1))
