---
navigation_title: EDOT Python
description: Release notes for Elastic Distribution of OpenTelemetry Python.
applies_to:
  stack:
  serverless:
    observability:
products:
  - id: cloud-serverless
  - id: observability
  - id: edot-sdk
---

# Elastic Distribution of OpenTelemetry Python release notes [edot-python-release-notes]

Review the changes, fixes, and more in each version of Elastic Distribution of OpenTelemetry Python.

To check for security updates, go to [Security announcements for the Elastic stack](https://discuss.elastic.co/c/announcements/security-announcements/31).

% Release notes include only features, enhancements, and fixes. Add breaking changes, deprecations, and known issues to the applicable release notes files.

% ## version.next [edot-python-X.X.X-release-notes]

% ### Features and enhancements [edot-python-X.X.X-features-enhancements]
% *

% ### Fixes [edot-python-X.X.X-fixes]
% *

## 1.20.0 [edot-python-1.20.0-release-notes]

### Features and enhancements [edot-python-1.20.0-features-enhancements]

- Bump OpenTelemetry to 1.46.2/0.67b2 ([#721](https://github.com/elastic/elastic-otel-python/pull/721))

  Upstream changes:
  * [opentelemetry-python 1.46.0](https://github.com/open-telemetry/opentelemetry-python/discussions/6014)
  * [opentelemetry-python 1.46.1](https://github.com/open-telemetry/opentelemetry-python/discussions/6023)
  * [opentelemetry-python 1.46.2](https://github.com/open-telemetry/opentelemetry-python/discussions/6095)
  * [opentelemetry-python-contrib 1.46.0](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5435)
  * [opentelemetry-python-contrib 1.46.2](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5500)
- Bump `opentelemetry-resource-detector-azure` to 0.4.0 ([#716](https://github.com/elastic/elastic-otel-python/pull/716))
- Add options to name HTTP server entry spans by URL path when no route is available and to group entry span names using wildcard patterns ([#704](https://github.com/elastic/elastic-otel-python/pull/704))
- Bump `opentelemetry-opamp-client` to 0.6b0 ([#713](https://github.com/elastic/elastic-otel-python/pull/713))

## 1.19.2 [edot-python-1.19.2-release-notes]

### Features and enhancements [edot-python-1.19.2-features-enhancements]

- Bump OpenTelemetry to 1.45.3/0.66b3 ([#710](https://github.com/elastic/elastic-otel-python/pull/710))

  Upstream changes:
  * [opentelemetry-python-contrib 1.45.3](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5423)

### Fixes [edot-python-1.19.2-fixes]

- Prevent warnings about ignored arguments at startup when using declarative configuration ([#708](https://github.com/elastic/elastic-otel-python/pull/708))

## 1.19.1 [edot-python-1.19.1-release-notes]

### Fixes [edot-python-1.19.1-fixes]

- Bump `opentelemetry-configuration` to 0.66b2 to match the distribution packages ([#693](https://github.com/elastic/elastic-otel-python/pull/693))

## 1.19.0 [edot-python-1.19.0-release-notes]

### Features and enhancements [edot-python-1.19.0-features-enhancements]

- Bump OpenTelemetry to 1.45.2/0.66b2 ([#682](https://github.com/elastic/elastic-otel-python/pull/682))

  Upstream changes:
  * [opentelemetry-python 1.45.2](https://github.com/open-telemetry/opentelemetry-python/discussions/5864)
  * [opentelemetry-python-contrib 1.45.2](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5265)
- Bump `opentelemetry-opamp-client` to 0.5b0, removing the `uuid-utils` dependency ([#672](https://github.com/elastic/elastic-otel-python/pull/672))

### Fixes [edot-python-1.19.0-fixes]

- Fix startup when `grpc` cannot be imported and the `http/protobuf` exporter is used ([#666](https://github.com/elastic/elastic-otel-python/pull/666))

## 1.18.0 [edot-python-1.18.0-release-notes]

### Features and enhancements [edot-python-1.18.0-features-enhancements]

- Bump OpenTelemetry to 1.45.1/0.66b1 ([#654](https://github.com/elastic/elastic-otel-python/pull/654))

  Upstream changes:
  * [opentelemetry-python 1.45.0](https://github.com/open-telemetry/opentelemetry-python/discussions/5691)
  * [opentelemetry-python 1.45.1](https://github.com/open-telemetry/opentelemetry-python/discussions/5754)
  * [opentelemetry-python-contrib 1.45.0](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/5104)
- Bump `opentelemetry-resource-detector-azure` to 0.3.0 ([#655](https://github.com/elastic/elastic-otel-python/pull/655))

## 1.17.0 [edot-python-1.17.0-release-notes]

### Features and enhancements [edot-python-1.17.0-features-enhancements]

- Bump `opentelemetry-opamp-client` to 0.4b0 ([#650](https://github.com/elastic/elastic-otel-python/pull/650))

## 1.16.1 [edot-python-1.16.1-release-notes]

### Fixes [edot-python-1.16.1-fixes]

- Fix handling of `OTEL_EXPORTER_OTLP_*HEADERS` environment variables for the `http/protobuf` exporter ([#645](https://github.com/elastic/elastic-otel-python/pull/645))

## 1.16.0 [edot-python-1.16.0-release-notes]

### Features and enhancements [edot-python-1.16.0-features-enhancements]

- Bump OpenTelemetry to 1.44.0/0.65b0 ([#616](https://github.com/elastic/elastic-otel-python/pull/616))

  Upstream changes:
  * [opentelemetry-python 1.44.0](https://github.com/open-telemetry/opentelemetry-python/discussions/5424)
  * [opentelemetry-python-contrib 1.44.0](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4825)
- Bump `opentelemetry-resourcedetector-gcp` to 1.14a0 ([#607](https://github.com/elastic/elastic-otel-python/pull/607))

## 1.15.0 [edot-python-1.15.0-release-notes]

### Features and enhancements [edot-python-1.15.0-features-enhancements]

- Bump OpenTelemetry to 1.43.0/0.64b0 ([#587](https://github.com/elastic/elastic-otel-python/pull/587))

  Upstream changes:
  * [opentelemetry-python 1.43.0](https://github.com/open-telemetry/opentelemetry-python/discussions/5350)
  * [opentelemetry-python-contrib 1.43.0](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4738)
- Bump `opentelemetry-opamp-client` to 0.3b0 ([#588](https://github.com/elastic/elastic-otel-python/pull/588))

## 1.14.0 [edot-python-1.14.0-release-notes]

### Features and enhancements [edot-python-1.14.0-features-enhancements]

- Bump OpenTelemetry to 1.42.1/0.63b1: dropped support Python 3.9 ([#572](https://github.com/elastic/elastic-otel-python/pull/572))

  Upstream changes:
  * [opentelemetry-python 1.42.0](https://github.com/open-telemetry/opentelemetry-python/discussions/5228)
  * [opentelemetry-python-contrib 1.42.0](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4604)
  * [opentelemetry-python 1.42.1](https://github.com/open-telemetry/opentelemetry-python/discussions/5245)
- Load `otel` resource detector as last to being able to override other detectors resource attributes with environment variables ([#532](https://github.com/elastic/elastic-otel-python/pull/532))

## 1.13.0 [edot-python-1.13.0-release-notes]

### Features and enhancements [edot-python-1.13.0-features-enhancements]

- Bump OpenTelemetry to 1.41.1/0.62b1 ([#546](https://github.com/elastic/elastic-otel-python/pull/546))

  Upstream changes:
  * [opentelemetry-python 1.41.0](https://github.com/open-telemetry/opentelemetry-python/discussions/5068)
  * [opentelemetry-python-contrib 1.41.0](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4411)
  * [opentelemetry-python-contrib 1.41.1](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4489)
- Bump `opentelemetry-resourcedetector-gcp` to latest, dropping our private `_gcp` entry point in favor of the upstream `gcp_resource_detector` ([#547](https://github.com/elastic/elastic-otel-python/pull/547))

### Fixes [edot-python-1.13.0-fixes]

- Consider `opentelemetry-instrumentation-logging` `LoggingHandler` when setting up logging ([#552](https://github.com/elastic/elastic-otel-python/pull/552))

## 1.12.0 [edot-python-1.12.0-release-notes]

### Features and enhancements [edot-python-1.12.0-features-enhancements]

- Bump OpenTelemetry to 1.40.0/0.61b0 ([#499](https://github.com/elastic/elastic-otel-python/pull/499))

  Upstream changes:
  * [opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python/discussions/4951)
  * [opentelemetry-python-contrib](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4296)

- Central configuration: Add support for `deactivate_instrumentations` to stop tracing for specific instrumentations at runtime (supports globbing, including `*` to switch off tracing for all instrumentations), requires Elastic Stack 9.4.0 ([#499](https://github.com/elastic/elastic-otel-python/pull/499))
- Move to upstream OpAMP client ([#512](https://github.com/elastic/elastic-otel-python/pull/512), [#517](https://github.com/elastic/elastic-otel-python/pull/517))
- Change Docker image to run as nonroot for k8s clusters restricting to runAsNonRoot ([#515](https://github.com/elastic/elastic-otel-python/pull/515))

## 1.11.0 [edot-python-1.11.0-release-notes]

### Features and enhancements [edot-python-1.11.0-features-enhancements]

- Bump OpenTelemetry to 1.38.0/0.59b0 ([#454](https://github.com/elastic/elastic-otel-python/pull/454))

  Upstream changes:
  * [opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python/discussions/4779)
  * [opentelemetry-python-contrib](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3865)
- Bump OpenTelemetry to 1.39.1/0.60b1 ([#455](https://github.com/elastic/elastic-otel-python/pull/455))

  Upstream changes:
  * [opentelemetry-python 1.39.0/0.60b0](https://github.com/open-telemetry/opentelemetry-python/discussions/4834)
  * [opentelemetry-python 1.39.1/0.60b1](https://github.com/open-telemetry/opentelemetry-python/discussions/4852)
  * [opentelemetry-python-contrib 1.39.0/0.60b0](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3997)
  * [opentelemetry-python-contrib 1.39.1/0.60b1](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/4022)

## 1.10.2 [edot-python-1.10.2-release-notes]

### Fixes [edot-python-1.10.2-fixes]

- Fix distro logging without a tty ([#436](https://github.com/elastic/elastic-otel-python/pull/436))

## 1.10.1 [edot-python-1.10.1-release-notes]

### Fixes [edot-python-1.10.1-fixes]

- Fix print of EDOT configuration at startup ([#431](https://github.com/elastic/elastic-otel-python/pull/431))

## 1.10.0 [edot-python-1.10.0-release-notes]

### Features and enhancements [edot-python-1.10.0-features-enhancements]

- Use by default a composite sampler, refer to [OpenTelemetry Probability Sampling specs](https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/) ([#410](https://github.com/elastic/elastic-otel-python/pull/410))
- Handle `ELASTIC_OTEL_OPAMP_HEADERS` env var for OpAMP authentication ([#411](https://github.com/elastic/elastic-otel-python/pull/411))
- Add support for mTLS authentication with OpAMP ([#419](https://github.com/elastic/elastic-otel-python/pull/419))

## 1.9.0 [edot-python-1.9.0-release-notes]

### Features and enhancements [edot-python-1.9.0-features-enhancements]

- Handle OTEL_LOG_LEVEL to tune OpenTelemetry SDK and EDOT SDK logging ([#397](https://github.com/elastic/elastic-otel-python/pull/397))
- Log OTel configuration variables at startup at info level ([#398](https://github.com/elastic/elastic-otel-python/pull/398))

### Fixes [edot-python-1.9.0-fixes]

- Make OpAMP client more robust ([#401](https://github.com/elastic/elastic-otel-python/pull/401))

## 1.8.0 [edot-python-1.8.0-release-notes]

### Features and enhancements [edot-python-1.8.0-features-enhancements]

- Central configuration: make the OpAMP agent more robust against server restarts ([#388](https://github.com/elastic/elastic-otel-python/pull/388))
- Bump OpenTelemetry to 1.37.0/0.58b0 ([#389](https://github.com/elastic/elastic-otel-python/pull/389))

  Upstream changes:
  * [opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python/discussions/4747)
  * [opentelemetry-python-contrib](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3750)

### Fixes [edot-python-1.8.0-fixes]

- Central configuration: suppress instrumentations for OpAMP client requests ([#384](https://github.com/elastic/elastic-otel-python/pull/384))

## 1.7.0 [edot-python-1.7.0-release-notes]

### Features and enhancements [edot-python-1.7.0-features-enhancements]

- distro: handle dynamic tracing sampling rate from central config (Tech Preview, requires stack 9.2) ([#367](https://github.com/elastic/elastic-otel-python/pull/367))
- Bump OpenTelemetry to 1.36.0/0.57b0 ([#373](https://github.com/elastic/elastic-otel-python/pull/373))

  Upstream changes:
  * [opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python/discussions/4706)
  * [opentelemetry-python-contrib](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3710)

## 1.6.0 [edot-python-1.6.0-release-notes]

### Features and enhancements [edot-python-1.6.0-features-enhancements]

- Prepend our own User agent to the OpenTelemetry SDK one ([#363](https://github.com/elastic/elastic-otel-python/pull/363))

  For the GRPC exported they will look like `elastic-otlp-grpc-python/1.6.0 OTel-OTLP-Exporter-Python/1.35.0 grpc-python/1.74.0 grpc-c/49.0.0 (linux; chttp2)` and for the http exporter like `elastic-otlp-http-python/1.6.0 OTel-OTLP-Exporter-Python/1.35.0`.
- Enable containerid resource detector to set the `container.id` attribute when running under a container using Linux cgroups ([#361](https://github.com/elastic/elastic-otel-python/pull/361))
- Bump to OTel 1.35.0: better handling of exporters timeout ([#360](https://github.com/elastic/elastic-otel-python/pull/360))

  Upstream changes:
  * [opentelemetry-python](https://github.com/open-telemetry/opentelemetry-python/discussions/4682)
  * [opentelemetry-python-contrib](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3634)

### Fixes [edot-python-1.6.0-fixes]

- Silence harmless warning about trace sampler rate not set ([#356](https://github.com/elastic/elastic-otel-python/pull/356))

## 1.5.0 [edot-python-1.5.0-release-notes]

### Features and enhancements [edot-python-1.5.0-features-enhancements]

- Switch default Tracing Sampler to `parentbased_traceidratio` ([#351](https://github.com/elastic/elastic-otel-python/pull/351))
- Acknowledge OpAMP remote config status changes ([#340](https://github.com/elastic/elastic-otel-python/pull/340))

## 1.4.0 [edot-python-1.4.0-release-notes]

### Features and enhancements [edot-python-1.4.0-features-enhancements]

* Introduced OpAMP agent for Central configuration in Tech Preview: the first option implemented is changing the logging level of EDOT Python. Central configuration will be available as Tech Preview in Elastic Stack 9.1 ([#320](https://github.com/elastic/elastic-otel-python/pull/320))

## 1.3.0 [edot-python-1.3.0-release-notes]

- Bump to OTel 1.34.1: dropped support for Python 3.8 ([#321](https://github.com/elastic/elastic-otel-python/pull/321))

  Upstream changes:
  * [https://github.com/open-telemetry/opentelemetry-python/discussions/4613](https://github.com/open-telemetry/opentelemetry-python/discussions/4613)
  * [https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3558](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3558)

## 1.2.0 [edot-python-1.2.0-release-notes]

- Bump to OTel 1.33.1: logs OTLP serialization improvements, stable `code` attributes used in logs ([#307](https://github.com/elastic/elastic-otel-python/pull/307))

  Upstream changes:
  * [https://github.com/open-telemetry/opentelemetry-python/discussions/4574](https://github.com/open-telemetry/opentelemetry-python/discussions/4574)
  * [https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3487](https://github.com/open-telemetry/opentelemetry-python-contrib/discussions/3487)
- Bump openai instrumentation to 1.1.1 in docker image ([#308](https://github.com/elastic/elastic-otel-python/pull/308))

## 1.1.0 [edot-python-1.1.0-release-notes]

- Bump to OTel 1.32.1: logging module autoinstrumentation improvements, explicit bucket advisory fixes, asyncclick instrumentation ([#293](https://github.com/elastic/elastic-otel-python/pull/293))
- Bump openai instrumentation to 1.1.0 in docker image ([#297](https://github.com/elastic/elastic-otel-python/pull/297))

## 1.0.0 [edot-python-1.0.0-release-notes]

- Enable opentelemetry-instrumentation-vertexai in edot-bootstrap ([#283](https://github.com/elastic/elastic-otel-python/pull/283))
- Bump openai instrumentation to 1.0.0 in docker image ([#275](https://github.com/elastic/elastic-otel-python/pull/275))
- Move docs to https://elastic.github.io/opentelemetry/ ([#282](https://github.com/elastic/elastic-otel-python/pull/282))

## 0.8.1 [edot-python-0.8.1-release-notes]

- Bump to OTel 1.31.1 ([#270](https://github.com/elastic/elastic-otel-python/pull/270))

## 0.8.0 [edot-python-0.8.0-release-notes]

- Remove some custom code in ElasticOpenTelemetryConfigurator ([#250](https://github.com/elastic/elastic-otel-python/pull/250))
- Introduce a resource detector sending server.instance.id ([#259](https://github.com/elastic/elastic-otel-python/pull/259))
- Bump to OTel 1.31.0: programmatic auto-instrumentation, added metrics and events for AWS Bedrock instrumentation ([#263](https://github.com/elastic/elastic-otel-python/pull/263))
- Bump elastic-opentelemetry-instrumentation-openai to 0.6.1 in Docker image and relax version dependency to ([#264](https://github.com/elastic/elastic-otel-python/pull/264))

## 0.7.0 [edot-python-0.7.0-release-notes]

- Bump to OTel 1.30.0: Python 3.13 support, pymssql instrumentation, basic GenAI tracing with AWS Bedrock ([#241](https://github.com/elastic/elastic-otel-python/pull/241))

## 0.6.1 [edot-python-0.6.1-release-notes]

- Bump opentelemetry-sdk-extension-aws to 2.1.0 ([#222](https://github.com/elastic/elastic-otel-python/pull/222))
- Bump opentelemetry-resourcedetector-gcp to 1.8.0a0 ([#229](https://github.com/elastic/elastic-otel-python/pull/229))
- Add OpenAI examples ([#226](https://github.com/elastic/elastic-otel-python/pull/226))

## 0.6.0 [edot-python-0.6.0-release-notes]

- Bump to OTel 1.29.0 ([#211](https://github.com/elastic/elastic-otel-python/pull/211))
- Bump elastic-opentelemetry-instrumentation-openai dependency to 0.6.0 ([#210](https://github.com/elastic/elastic-otel-python/pull/210))

## 0.5.0 [edot-python-0.5.0-release-notes]

- Enable by default cloud resource detectors for AWS, Azure and GCP ([#198](https://github.com/elastic/elastic-otel-python/pull/198))
- Introduce edot-bootstrap, like opentelemetry-bootstrap but with EDOT Openai instrumentation ([#196](https://github.com/elastic/elastic-otel-python/pull/196))
- Add docs for tracing with manual spans and metrics ([#189](https://github.com/elastic/elastic-otel-python/pull/189))
- Set OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE to DELTA ([#197](https://github.com/elastic/elastic-otel-python/pull/197))
- Bump elastic-opentelemetry-instrumentation-openai dependency to 0.5.0 ([#204](https://github.com/elastic/elastic-otel-python/pull/204))

## 0.4.1 [edot-python-0.4.1-release-notes]

- Bump to OTel 1.28.2 ([#185](https://github.com/elastic/elastic-otel-python/pull/185))

## 0.4.0 [edot-python-0.4.0-release-notes]

- Bump to OTel 1.28.1 ([#169](https://github.com/elastic/elastic-otel-python/pull/169))
- Enable log events by default ([#154](https://github.com/elastic/elastic-otel-python/pull/154))
- Add musl autoinstrumentation to Docker image for OTel Kubernetes operator ([#162](https://github.com/elastic/elastic-otel-python/pull/162))
- Add documentation for logging enablement ([#153](https://github.com/elastic/elastic-otel-python/pull/153))
- Add flask autoinstrumentation example ([#168](https://github.com/elastic/elastic-otel-python/pull/168))

## 0.3.0 [edot-python-0.3.0-release-notes]

- Build Python 3.12 Docker image for OTel Kubernetes operator ([#132](https://github.com/elastic/elastic-otel-python/pull/132), [#136](https://github.com/elastic/elastic-otel-python/pull/136), [#137](https://github.com/elastic/elastic-otel-python/pull/137))
- Make the distro loading more robust against ImportError
  Exception when loading instrumentations ([#132](https://github.com/elastic/elastic-otel-python/pull/132))
- Add some types in resource detectors ([#133](https://github.com/elastic/elastic-otel-python/pull/133))

## 0.2.0 [edot-python-0.2.0-release-notes]

- Added some documentation ([#110](https://github.com/elastic/elastic-otel-python/pull/110))
- Bump to OTel 1.27.0 ([#117](https://github.com/elastic/elastic-otel-python/pull/117))
- Enabled `os` resource detector by default ([#117](https://github.com/elastic/elastic-otel-python/pull/117))

## 0.1.0 [edot-python-0.1.0-release-notes]

First release.
