# Elastic Distribution of OpenTelemetry Python Changelog

## v1.20.0

- Bump OpenTelemetry to 1.46.2/0.67b2 (#721)

  Upstream changes:
  * 1.46.0 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/6014
  * 1.46.1 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/6023
  * 1.46.2 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/6095
  * 1.46.0 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5435
  * 1.46.1 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5438
  * 1.46.2 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5500
- Bump `opentelemetry-resource-detector-azure` to 0.4.0 (#716)
- Add options to name HTTP server entry spans by URL path when no route is available and to group entry span names using wildcard patterns (#704)
- Bump `opentelemetry-opamp-client` to 0.6b0 (#713)

## v1.19.2

- Bump OpenTelemetry to 1.45.3/0.66b3 (#710)

  Upstream changes:
  * 1.45.3 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5423
- Prevent warnings about ignored arguments at startup when using declarative configuration (#708)

## v1.19.1

- Bump `opentelemetry-configuration` to 0.66b2 to match the distribution packages (#693)

## v1.19.0

- Bump OpenTelemetry to 1.45.2/0.66b2 (#682)

  Upstream changes:
  * 1.45.2 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/5864
  * 1.45.2 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5265
- Bump `opentelemetry-opamp-client` to 0.5b0, removing the `uuid-utils` dependency (#672)
- Fix startup when `grpc` cannot be imported and the `http/protobuf` exporter is used (#666)

## v1.18.0

- Bump OpenTelemetry to 1.45.1/0.66b1 (#654)

  Upstream changes:
  * 1.45.0 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/5691
  * 1.45.1 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/5754
  * 1.45.0 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5104
- Bump `opentelemetry-resource-detector-azure` to 0.3.0 (#655)

## v1.17.0

- Bump `opentelemetry-opamp-client` to 0.4b0 (#650)

## v1.16.1

- Fix handling of `OTEL_EXPORTER_OTLP_*HEADERS` environment variables for the `http/protobuf` exporter (#645)

## v1.16.0

- Bump OpenTelemetry to 1.44.0/0.65b0 (#616)

  Upstream changes:
  * 1.44.0 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/5424
  * 1.44.0 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4825
- Bump `opentelemetry-resourcedetector-gcp` to 1.14a0 (#607)

## v1.15.0

- Bump OpenTelemetry to 1.43.0/0.64b0 (#587)

  Upstream changes:
  * 1.43.0 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/5350
  * 1.43.0 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4738
- Bump `opentelemetry-opamp-client` to 0.3b0 (#588)

## v1.14.0

- Bump OpenTelemetry to 1.42.1/0.63b1: dropped support for Python 3.9 (#572)

  Upstream changes:
  * 1.42.0 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/5228
  * 1.42.0 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4604
  * 1.42.1 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/5245
- Load `otel` resource detector as last to being able to override other detectors resource attributes with environment variables (#532)

## v1.13.0

- Bump OpenTelemetry to 1.41.1/0.62b1 (#546)

  Upstream changes:
  * 1.41.0 core changes: https://github.com/open-telemetry/opentelemetry-python/discussions/5068
  * 1.41.0 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4411
  * 1.41.1 -contrib changes: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4489
- Bump `opentelemetry-resourcedetector-gcp` to latest, dropping our private `_gcp` entry point in favor of the upstream `gcp_resource_detector` (#547)
- Consider `opentelemetry-instrumentation-logging` `LoggingHandler` when setting up logging (#552)

## v1.12.0

- Bump OpenTelemetry to 1.40.0/0.61b0 (#499)

  Upstream changes:
  * https://github.com/open-telemetry/opentelemetry-python/discussions/4951
  * https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4296

- Add support for Central Config `deactivate_instrumentations` where we can stop tracing for specific instrumentations at runtime, requires Elastic Stack 9.4.0 (#510)
- Move to upstream OpAMP client (#512, #517)
- Change Docker image to run as nonroot for k8s clusters restricting to runAsNonRoot (#515)

## v1.11.0

- Bump OpenTelemetry to 1.38.0/0.59b0 (#454)

  Upstream changes:
  * https://github.com/open-telemetry/opentelemetry-python/discussions/4779
  * https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3865
- Bump OpenTelemetry to 1.39.1/0.60b1 (#455)

  Upstream changes:
  * 1.39.0/0.60b0: https://github.com/open-telemetry/opentelemetry-python/discussions/4834
  * 1.39.1/0.60b1: https://github.com/open-telemetry/opentelemetry-python/discussions/4852
  * 1.39.0/0.60b0: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3997
  * 1.39.1/0.60b1: https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4022

## v1.10.2

- Fix distro logging without a tty (#436)

## v1.10.1

- Fix print of EDOT configuration at startup (#431)

## v1.10.0

- Wire up composite sampler (#410)
- Handle `ELASTIC_OTEL_OPAMP_HEADERS` env var for OpAMP authentication (#411)
- Add support for mTLS authentication with OpAMP (#419)

## v1.9.0

- Handle `OTEL_LOG_LEVEL` to tune OpenTelemetry SDK and EDOT SDK logging (#397)
- Log OTel configuration variables at startup at info level (#398)
- Make OpAMP client more robust (#401)

## v1.8.0

- Central configuration: make the OpAMP agent more robust against server restarts (#388)
- Central configuration: suppress instrumentations for OpAMP client requests (#384)
- Bump OpenTelemetry to 1.37.0/0.58b0 (#389)

  Upstream changes:
  * https://github.com/open-telemetry/opentelemetry-python/discussions/4747
  * https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3750

## v1.7.0

- distro: handle dynamic tracing sampling rate from central config (requires stack 9.2) (#367)
- Bump OpenTelemetry to 1.36.0/0.57b0 (#373)

  Upstream changes:
  * https://github.com/open-telemetry/opentelemetry-python/discussions/4706
  * https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3710

## v1.6.0

- Prepend our own User agent to the OpenTelemetry SDK one (#363)
- Enable containerid resource detector (#361)
- Silence harmless warning about trace sampler rate not set (#356)
- Bump to OTel 1.35.0 (#360)

  Upstream changes:
  * https://github.com/open-telemetry/opentelemetry-python/discussions/4682
  * https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3634

## v1.5.0

- Switch default sampler to `parentbased_traceidratio` (#351)
- Acknowledge OpAMP remote config status changes (#340)

## v1.4.0

- Introduce OpAMP agent for Central configuration. Central configuration will be available in Elastic Stack 9.1 (#320)

## v1.3.0

- Bump to OTel 1.34.1: dropped support for Python 3.8 (#321)

  Upstream changes:
  * https://github.com/open-telemetry/opentelemetry-python/discussions/4613
  * https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3558

## v1.2.0

- Bump to OTel 1.33.1: logs OTLP serialization improvements, stable `code` attributes used in logs (#307)

  Upstream changes:
  * https://github.com/open-telemetry/opentelemetry-python/discussions/4574
  * https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3487
- Bump openai instrumentation to 1.1.1 in docker image (#308)

## v1.1.0

- Bump to OTel 1.32.1: logging module autoinstrumentation improvements, explicit bucket advisory fixes, asyncclick instrumentation (#293)
- Bump openai instrumentation to 1.1.0 in docker image (#297)

## v1.0.0

- Enable opentelemetry-instrumentation-vertexai in edot-bootstrap (#283)
- Bump openai instrumentation to 1.0.0 in docker image (#275)
- Move docs to https://elastic.github.io/opentelemetry/ (#282)

## v0.8.1

- Bump to OTel 1.31.1 (#270)

## v0.8.0

- Remove some custom code in ElasticOpenTelemetryConfigurator (#250)
- Introduce a resource detector sending server.instance.id (#259)
- Bump to OTel 1.31.0: programmatic auto-instrumentation, added metrics and events for AWS Bedrock instrumentation (#263)
- Bump elastic-opentelemetry-instrumentation-openai to 0.6.1 in Docker image and relax version dependency to (#264)

## v0.7.0

- Bump to OTel 1.30.0: Python 3.13 support, pymssql instrumentation, basic GenAI tracing with AWS Bedrock (#241)

## v0.6.1

- Bump opentelemetry-sdk-extension-aws to 2.1.0 (#222)
- Bump opentelemetry-resourcedetector-gcp to 1.8.0a0 (#229)
- Add OpenAI examples (#226)

## v0.6.0

- Bump to OTel 1.29.0 (#211)
- Bump elastic-opentelemetry-instrumentation-openai dependency to 0.6.0 (#210)

## v0.5.0

- Enable by default cloud resource detectors for AWS, Azure and GCP (#198)
- Introduce edot-bootstrap, like opentelemetry-bootstrap but with EDOT Openai instrumentation (#196)
- Add docs for tracing with manual spans and metrics (#189)
- Set `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE` to `DELTA` (#197)
- Bump elastic-opentelemetry-instrumentation-openai dependency to 0.5.0 (#204)

## v0.4.1

- Bump to OTel 1.28.2 (#185)

## v0.4.0

- Bump to OTel 1.28.1 (#169)
- Enable log events by default (#154)
- Add musl autoinstrumentation to Docker image for OTel Kubernetes operator (#162)
- Add documentation for logging enablement (#153)
- Add flask autoinstrumentation example (#168)

## v0.3.0

- Build Python 3.12 Docker image for OTel Kubernetes operator (#132, #136. #137)
- Make the distro loading more robust against ImportError
  Exception when loading instrumentations (#132)
- Add some types in resource detectors (#133)

## v0.2.0

- Added some documentation (#110)
- Bump to OTel 1.27.0 (#117)
- Enabled `os` resource detector by default (#117)

## v0.1.0

First release.
