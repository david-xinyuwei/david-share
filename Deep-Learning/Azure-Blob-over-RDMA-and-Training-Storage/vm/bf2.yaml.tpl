logging:
  type: syslog
  level: log_err
components:
  - libfuse
  - block_cache
  - attr_cache
  - azstorage
libfuse:
  attribute-expiration-sec: 120
  entry-expiration-sec: 120
  negative-entry-expiration-sec: 240
block_cache:
  block-size-mb: 16
  mem-size-mb: 65536
  prefetch: 16
  parallelism: 256
attr_cache:
  timeout-sec: 7200
azstorage:
  type: block
  account-name: __ACC__
  endpoint: https://__ACC__.blob.core.windows.net
  mode: msi
  container: __CONTAINER__
