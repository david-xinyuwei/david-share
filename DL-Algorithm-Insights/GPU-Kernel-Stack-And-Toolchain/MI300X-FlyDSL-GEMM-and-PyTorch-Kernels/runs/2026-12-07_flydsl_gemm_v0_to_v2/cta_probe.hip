// Where does each CTA run, and when?  Launch a grid with the same shape and per-CTA resources as
// v1 / v2 (256 threads, 64 KB LDS) or v0 128x128 (64 threads; 16 KB LDS caps a CU at 4 CTAs, as
// v0's registers do), and let every CTA record its XCC id, HW_ID (SE / CU / SIMD) and start / end time.
// usage: cta_probe <grid x> <grid y> <threads> <LDS bytes> <spin us>   -> CSV on stdout
#include <hip/hip_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <vector>

#define HWREG(id, off, size) ((id) | ((off) << 6) | (((size) - 1) << 11))

__global__ void probe(unsigned long long* rec, unsigned long long spin) {
  extern __shared__ unsigned lds[];
  unsigned long long t0 = wall_clock64();
  if (threadIdx.x == 0) lds[0] = blockIdx.x;
  __syncthreads();
  unsigned long long t1;
  do { t1 = wall_clock64(); } while (t1 - t0 < spin);
  if (threadIdx.x == 0) {
    unsigned hw = __builtin_amdgcn_s_getreg(HWREG(4, 0, 32));    // HW_REG_HW_ID
    unsigned xcc = __builtin_amdgcn_s_getreg(HWREG(20, 0, 16));  // HW_REG_XCC_ID (gfx940 and later)
    unsigned long long i = blockIdx.x + (unsigned long long)blockIdx.y * gridDim.x;
    rec[i * 4 + 0] = ((unsigned long long)xcc << 32) | hw;
    rec[i * 4 + 1] = t0;
    rec[i * 4 + 2] = t1;
    rec[i * 4 + 3] = lds[0];
  }
}

int main(int argc, char** argv) {
  if (argc < 6) { fprintf(stderr, "usage: cta_probe gx gy threads lds_bytes spin_us\n"); return 2; }
  int gx = atoi(argv[1]), gy = atoi(argv[2]), th = atoi(argv[3]), lds = atoi(argv[4]);
  double spin_us = atof(argv[5]);
  int rate_khz = 0;
  hipDeviceGetAttribute(&rate_khz, hipDeviceAttributeWallClockRate, 0);
  unsigned long long spin = (unsigned long long)(spin_us * rate_khz / 1000.0);
  size_t n = (size_t)gx * gy;
  unsigned long long* d = nullptr;
  if (hipMalloc(&d, n * 32) != hipSuccess) return 3;
  hipFuncSetAttribute((const void*)probe, hipFuncAttributeMaxDynamicSharedMemorySize, lds);
  hipLaunchKernelGGL(probe, dim3(gx, gy), dim3(th), lds, 0, d, spin);  // warm-up, not recorded
  hipDeviceSynchronize();
  hipMemset(d, 0, n * 32);
  hipLaunchKernelGGL(probe, dim3(gx, gy), dim3(th), lds, 0, d, spin);
  hipError_t e = hipDeviceSynchronize();
  std::vector<unsigned long long> h(n * 4);
  hipMemcpy(h.data(), d, n * 32, hipMemcpyDeviceToHost);
  printf("# grid %d x %d, %d threads, %d B LDS, spin %.1f us, wall clock %d kHz, status %s\n",
         gx, gy, th, lds, spin_us, rate_khz, hipGetErrorString(e));
  printf("i,bx,by,xcc_reg,hw_id,t0,t1\n");
  for (size_t i = 0; i < n; i++) {
    unsigned long long a = h[i * 4];
    printf("%zu,%zu,%zu,%llu,%llu,%llu,%llu\n", i, i % gx, i / gx, a >> 32, a & 0xffffffffULL, h[i * 4 + 1], h[i * 4 + 2]);
  }
  return e == hipSuccess ? 0 : 1;
}
