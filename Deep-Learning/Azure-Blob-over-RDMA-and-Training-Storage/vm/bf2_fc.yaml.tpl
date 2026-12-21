logging:
  type: syslog
  level: log_err
components:
  - libfuse
  - file_cache
  - attr_cache
  - azstorage
libfuse:
  attribute-expiration-sec: 120
  entry-expiration-sec: 120
  negative-entry-expiration-sec: 240
file_cache:
  path: /mnt/nvme/bf2fc
  timeout-sec: 120
  max-size-mb: 400000
  cleanup-on-start: true
attr_cache:
  timeout-sec: 7200
azstorage:
  type: block
  account-name: __ACC__
  endpoint: https://__ACC__.blob.core.windows.net
  mode: msi
  container: __CONTAINER__
