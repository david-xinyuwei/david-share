// Download/upload N blobs of one size with the Azure C++ SDK (managed identity) and report
// throughput plus process CPU core-seconds per GiB (getrusage user+sys) as one JSON line.
#include <azure/identity/managed_identity_credential.hpp>
#include <azure/storage/blobs.hpp>

#include <sys/resource.h>

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <random>
#include <string>
#include <thread>
#include <vector>

using namespace Azure::Storage::Blobs;

static double cpu_seconds() {
  rusage ru{};
  getrusage(RUSAGE_SELF, &ru);
  return ru.ru_utime.tv_sec + ru.ru_utime.tv_usec / 1e6 + ru.ru_stime.tv_sec + ru.ru_stime.tv_usec / 1e6;
}

static double sys_busy_seconds() {
  FILE* f = std::fopen("/proc/stat", "r");
  unsigned long long v[10] = {0};
  if (f) {
    std::fscanf(f, "cpu %llu %llu %llu %llu %llu %llu %llu %llu %llu %llu", &v[0], &v[1], &v[2], &v[3], &v[4], &v[5],
                &v[6], &v[7], &v[8], &v[9]);
    std::fclose(f);
  }
  unsigned long long busy = v[0] + v[1] + v[2] + v[5] + v[6] + v[7];
  return busy / static_cast<double>(sysconf(_SC_CLK_TCK));
}

int main(int argc, char** argv) {
  std::string url, container = "sdk", prefix = "b", mode = "download";
  uint64_t size = 0;
  int count = 0, threads = 1, conc = 1;
  uint64_t chunk = 8ull << 20;
  for (int i = 1; i + 1 < argc; i += 2) {
    std::string k = argv[i], v = argv[i + 1];
    if (k == "--url") url = v;
    else if (k == "--container") container = v;
    else if (k == "--prefix") prefix = v;
    else if (k == "--mode") mode = v;
    else if (k == "--size") size = std::stoull(v);
    else if (k == "--count") count = std::stoi(v);
    else if (k == "--threads") threads = std::stoi(v);
    else if (k == "--concurrency") conc = std::stoi(v);
    else if (k == "--chunk") chunk = std::stoull(v);
  }
  if (url.empty() || size == 0 || count == 0) {
    std::cerr << "usage: --url https://acct.blob.core.windows.net --size BYTES --count N [--threads T] "
                 "[--concurrency C] [--chunk BYTES] [--mode upload|download] [--prefix p] [--container c]\n";
    return 2;
  }
  auto cred = std::make_shared<Azure::Identity::ManagedIdentityCredential>();
  BlobContainerClient cc(url + "/" + container, cred);

  std::atomic<int> next{0};
  std::atomic<uint64_t> bytes{0};
  std::atomic<int> errors{0};
  std::vector<std::thread> pool;
  std::vector<uint8_t> src;
  if (mode == "upload") {
    src.resize(size);
    std::mt19937_64 rng(42);
    for (size_t i = 0; i + 8 <= src.size(); i += 8) {
      uint64_t r = rng();
      std::memcpy(&src[i], &r, 8);
    }
  }
  // warm-up: one token + one small request outside the timed window
  try {
    cc.GetProperties();
  } catch (const std::exception& e) {
    std::cerr << "warmup failed: " << e.what() << "\n";
    return 3;
  }

  double c0 = cpu_seconds(), s0 = sys_busy_seconds();
  auto t0 = std::chrono::steady_clock::now();
  for (int t = 0; t < threads; ++t) {
    pool.emplace_back([&]() {
      std::vector<uint8_t> buf;
      if (mode == "download") buf.resize(size);
      for (int i = next++; i < count; i = next++) {
        auto bc = cc.GetBlockBlobClient(prefix + std::to_string(i));
        try {
          if (mode == "upload") {
            UploadBlockBlobFromOptions o;
            o.TransferOptions.SingleUploadThreshold = static_cast<int64_t>(chunk);
            o.TransferOptions.ChunkSize = static_cast<int64_t>(chunk);
            o.TransferOptions.Concurrency = conc;
            bc.UploadFrom(src.data(), src.size(), o);
            bytes += size;
          } else {
            DownloadBlobToOptions o;
            o.TransferOptions.InitialChunkSize = static_cast<int64_t>(chunk);
            o.TransferOptions.ChunkSize = static_cast<int64_t>(chunk);
            o.TransferOptions.Concurrency = conc;
            auto r = bc.DownloadTo(buf.data(), buf.size(), o);
            bytes += static_cast<uint64_t>(r.Value.BlobSize);
          }
        } catch (const std::exception& e) {
          ++errors;
          std::cerr << "blob " << i << ": " << e.what() << "\n";
        }
      }
    });
  }
  for (auto& th : pool) th.join();
  double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
  double cpu = cpu_seconds() - c0, sysbusy = sys_busy_seconds() - s0;
  double gib = bytes.load() / double(1ull << 30);
  std::printf(
      "{\"mode\":\"%s\",\"size\":%llu,\"count\":%d,\"threads\":%d,\"concurrency\":%d,\"chunk\":%llu,"
      "\"bytes\":%llu,\"errors\":%d,\"seconds\":%.3f,\"GBps\":%.3f,\"proc_cpu_s\":%.3f,"
      "\"proc_core_s_per_GiB\":%.4f,\"sys_busy_s\":%.3f,\"sys_core_s_per_GiB\":%.4f}\n",
      mode.c_str(), (unsigned long long)size, count, threads, conc, (unsigned long long)chunk,
      (unsigned long long)bytes.load(), errors.load(), secs, bytes.load() / secs / 1e9, cpu, gib > 0 ? cpu / gib : 0.0,
      sysbusy, gib > 0 ? sysbusy / gib : 0.0);
  return errors.load() == 0 ? 0 : 1;
}
