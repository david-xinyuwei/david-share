// 探针：把教程 v0 左上角那一块（C 的第 0–15 行、第 0–15 列）的两条 MFMA 单独拿出来跑，
// 每条之后把 64 个 lane 的 4 个累加值存出来看。数据、lane 分工和 v0 相同（v0.py 第 52、53、66、67 行）。
// 运行：hipcc --offload-arch=gfx942 -O2 -o mfma_probe mfma_probe.hip && ./mfma_probe
#include <hip/hip_runtime.h>
#include <cstdio>
#include <cstring>

typedef short short4_ __attribute__((ext_vector_type(4)));
typedef float float4_ __attribute__((ext_vector_type(4)));

__global__ void two_mfma(const unsigned short* A, const unsigned short* B, float* out) {
  int l = threadIdx.x;                       // 一个 wave，64 个 lane
  int row = l % 16, kg = l / 16;             // v0.py：row = tid % 16，kg = tid // 16
  const unsigned short* a = A + row * 32 + 8 * kg;  // A 第 row 行，K 的第 8kg 到 8kg+7 个
  const unsigned short* b = B + row * 32 + 8 * kg;  // B 第 row 行（存储里 B 是 N 行 K 列）
  short4_ a0 = {(short)a[0], (short)a[1], (short)a[2], (short)a[3]};
  short4_ a1 = {(short)a[4], (short)a[5], (short)a[6], (short)a[7]};
  short4_ b0 = {(short)b[0], (short)b[1], (short)b[2], (short)b[3]};
  short4_ b1 = {(short)b[4], (short)b[5], (short)b[6], (short)b[7]};
  float4_ acc = {0.f, 0.f, 0.f, 0.f};
  acc = __builtin_amdgcn_mfma_f32_16x16x16bf16_1k(a0, b0, acc, 0, 0, 0);  // 第 1 条：每个 lane 的前 4 个数
  for (int r = 0; r < 4; ++r) out[l * 4 + r] = acc[r];                    // 多存这一次，看中间值
  acc = __builtin_amdgcn_mfma_f32_16x16x16bf16_1k(a1, b1, acc, 0, 0, 0);  // 第 2 条：后 4 个数，接着加
  for (int r = 0; r < 4; ++r) out[256 + l * 4 + r] = acc[r];
}

static unsigned short bf16(float f) {  // 1 到 32 的整数在 bf16 里是精确的：取 fp32 的高 16 位
  unsigned int u;
  memcpy(&u, &f, 4);
  return (unsigned short)(u >> 16);
}

int main() {
  unsigned short hA[32 * 32], hB[32 * 32];
  for (int m = 0; m < 32; ++m)
    for (int k = 0; k < 32; ++k) hA[m * 32 + k] = bf16(m + 1.f), hB[m * 32 + k] = bf16(m + 1.f);  // 第 m 行全是 m+1
  unsigned short *dA, *dB;
  float *dO, hO[512];
  hipMalloc(&dA, sizeof hA);
  hipMalloc(&dB, sizeof hB);
  hipMalloc(&dO, sizeof hO);
  hipMemcpy(dA, hA, sizeof hA, hipMemcpyHostToDevice);
  hipMemcpy(dB, hB, sizeof hB, hipMemcpyHostToDevice);
  two_mfma<<<1, 64>>>(dA, dB, dO);
  hipMemcpy(hO, dO, sizeof hO, hipMemcpyDeviceToHost);
  for (int h = 0; h < 2; ++h) {
    const float* o = hO + h * 256;
    printf("第 %d 条 MFMA 之后  lane 5 的 4 个累加值：%g %g %g %g\n", h + 1, o[20], o[21], o[22], o[23]);
  }
  printf("C[3,5] 在 lane 5 的第 4 个累加值：%g -> %g\n", hO[23], hO[256 + 23]);
  int ok = 1;  // lane l 的第 r 个值是 C 的第 4*(l/16)+r 行、第 l%16 列：16 对和 32 对 (m+1)*(n+1)
  for (int h = 0; h < 2; ++h)
    for (int l = 0; l < 64; ++l)
      for (int r = 0; r < 4; ++r) {
        int m = 4 * (l / 16) + r, n = l % 16;
        ok &= hO[h * 256 + l * 4 + r] == 16.f * (h + 1) * (m + 1) * (n + 1);
      }
  printf("512 个值都等于 16 x (m+1) x (n+1) 和 32 x (m+1) x (n+1)：%s\n", ok ? "True" : "False");
  return ok ? 0 : 1;
}
