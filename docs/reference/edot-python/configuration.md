---
navigation_title: Configuration
description: Configure the Elastic Distribution of OpenTelemetry Python (EDOT Python) to send data to Elastic.
applies_to:
  stack:
  serverless:
    observability:
  product:
    edot_python: ga
products:
  - id: cloud-serverless
  - id: observability
  - id: edot-sdk
---

# Configure the EDOT Python agent

Configure the {{edot}} Python (EDOT Python) to send data to Elastic.

## Configuration method

Configure the OpenTelemetry SDK through the mechanisms [documented on the OpenTelemetry website](https://opentelemetry.io/docs/zero-code/python/configuration/). EDOT Python is typically configured with `OTEL_*` environment variables defined by the OpenTelemetry spec. For example:

```sh
export OTEL_SERVICE_NAME=<app-name>
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=<env-name>
export OTEL_EXPORTER_OTLP_ENDPOINT=https://my-deployment.ingest.us-west1.gcp.cloud.es.io
export OTEL_EXPORTER_OTLP_HEADERS="Authorization=ApiKey P....l"
opentelemetry-instrument <command to start your service>
```

Use `OTEL_SERVICE_NAME` to set the service name. If `service.name` is also set in `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SERVICE_NAME` takes precedence. For a step-by-step setup, refer to [Set up the EDOT Python agent](/reference/edot-python/setup/index.md).

## Declarative configuration

```{applies_to}
product:
  edot_python: preview 1.19.0
```
Declarative configuration describes resources, telemetry pipelines, sampling, and propagation in a YAML or JSON file. Use it when you want a single, version-controlled configuration file, or when you need options that environment variables can't express, such as rule-based sampling. EDOT Python can load this file through the experimental OpenTelemetry configuration package. For details, refer to the [upstream Python declarative configuration documentation](https://opentelemetry-python.readthedocs.io/en/latest/sdk/configuration.html).

### Install configuration support

Install EDOT Python with the `config` extra in your application's environment, then install the instrumentations for your application's libraries:

```sh
pip install 'elastic-opentelemetry[config]'
edot-bootstrap --action=install
```

### Create the configuration file

Save the following as `edot-python-config.yaml`. It reproduces EDOT's default OTLP/gRPC pipelines, initial sampling policy, delta metric temporality, turned off exemplars, and resource detector order. Adjust the cloud-detector list as described in the next section.

```yaml
# Install elastic-opentelemetry[config] and set OTEL_CONFIG_FILE to this file.
# Run through EDOT's opentelemetry-instrument entry point to retain its
# instrumentation setup, runtime-metric filtering, and central configuration.
# Declarative SDK construction does not retain EDOT's exporter user-agent or
# DefaultSampler wrapper, so central sampling-rate updates are unavailable.
file_format: "1.0"
disabled: ${OTEL_SDK_DISABLED:-false}
log_level: ${OTEL_LOG_LEVEL:-warn}

resource:
  detection/development:
    detectors:
      - process_runtime: {}
      - os: {}
      - telemetry_distro: {}
      - service_instance: {}
      - containerid: {}

      # YAML cannot select detectors conditionally. Replace the following cloud
      # resource detectors entries with the appropriate list for your environment.
      # AWS
      - aws_ec2: {}
      - aws_ecs: {}
      - aws_eks: {}
      - aws_elastic_beanstalk: {}
      - aws_lambda: {}
      # Azure
      - azure_app_service: {}
      - azure_functions: {}
      - azure_vm: {}
      # Google cloud
      - gcp_resource_detector: {}

      # Keep last: applies OTEL_RESOURCE_ATTRIBUTES and then OTEL_SERVICE_NAME,
      # preserving EDOT's environment-variable precedence over detection.
      - otel: {}

propagator:
  composite_list: ${OTEL_PROPAGATORS:-tracecontext,baggage}

tracer_provider:
  processors:
    - batch:
        exporter:
          otlp_grpc:
            endpoint: ${OTEL_EXPORTER_OTLP_ENDPOINT}
            headers_list: ${OTEL_EXPORTER_OTLP_HEADERS}
  sampler:
    composite/development:
      parent_threshold:
        root:
          probability:
            ratio: ${OTEL_TRACES_SAMPLER_ARG:-1.0}

meter_provider:
  exemplar_filter: ${OTEL_METRICS_EXEMPLAR_FILTER:-always_off}
  readers:
    - periodic:
        exporter:
          otlp_grpc:
            endpoint: ${OTEL_EXPORTER_OTLP_ENDPOINT}
            headers_list: ${OTEL_EXPORTER_OTLP_HEADERS}
            temporality_preference: ${OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE:-delta}

logger_provider:
  processors:
    - batch:
        exporter:
          otlp_grpc:
            endpoint: ${OTEL_EXPORTER_OTLP_ENDPOINT}
            headers_list: ${OTEL_EXPORTER_OTLP_HEADERS}
```

The `otel` detector reads `OTEL_RESOURCE_ATTRIBUTES` and `OTEL_SERVICE_NAME`. Keeping it last lets those values override detected resource attributes, with `OTEL_SERVICE_NAME` taking precedence when both variables specify a service name.

EDOT normally selects cloud detectors automatically. A static YAML file cannot express that selection. The example uses EDOT's fallback list for environments outside AWS Lambda, Azure Functions, Google Cloud Run, and Kubernetes. In those environments, replace the six cloud detectors according to the comments in the example. Preserve the base detectors and the final `otel` detector.

### Start your application

Set `OTEL_CONFIG_FILE` to the file's path and start your application with `opentelemetry-instrument`:

```sh
export OTEL_CONFIG_FILE="$PWD/edot-python-config.yaml"
export OTEL_SERVICE_NAME=my-service
export OTEL_EXPORTER_OTLP_ENDPOINT=https://my-deployment.ingest.us-west1.gcp.cloud.es.io
export OTEL_EXPORTER_OTLP_HEADERS="Authorization=ApiKey P....l"
opentelemetry-instrument python app.py
```

The example reads the endpoint and authentication headers from the environment. If no endpoint is set, the exporters use their local collector default. To change the initial sampling ratio, set `OTEL_TRACES_SAMPLER_ARG` to a number between `0.0` and `1.0`. Metric temporality values must be lowercase, for example `delta`.

The file controls SDK construction. Environment settings with declarative equivalents must be represented in the file, for example through `${VAR}` or `${VAR:-default}` references. The example keeps the default gRPC exporters. To switch to HTTP or select a different sampler, edit the file instead of setting `OTEL_EXPORTER_OTLP_PROTOCOL` or `OTEL_TRACES_SAMPLER`.

### Rule-based sampling

Use the experimental rule-based sampler to exclude spans based on attributes available when a span starts. Both examples drop HTTP server spans for `/rolldice`. The placement of the rule determines whether it also applies to spans with a parent.

Replace `tracer_provider.sampler` in the configuration above with the block from one of the following examples. Keep the existing processors, exporters, and other provider settings.

#### Exclude only root spans

Place the rule under `parent_threshold.root` to drop matching root spans and sample all other root spans. Spans with a valid parent context follow their parent's sampling decision, even when the request path is `/rolldice`.

```yaml
tracer_provider:
  ... # Keep existing processors and exporters.
  sampler:
    composite/development:
      parent_threshold:
        root:
          rule_based:
            rules:
              - span_kinds:
                  - server
                attribute_patterns:
                  key: url.path
                  included:
                    - /rolldice
                sampler:
                  always_off:
              - sampler:
                  probability:
                    ratio: 1.0
```

#### Exclude spans regardless of parent context

Evaluate the exclusion before `parent_threshold` to drop matching spans even when their parent was sampled. All other spans reach `parent_threshold`, which follows the parent's sampling decision when there is a valid parent context and samples all remaining root spans.

```yaml
tracer_provider:
  ... # Keep existing processors and exporters.
  sampler:
    composite/development:
      rule_based:
        rules:
          - span_kinds:
              - server
            attribute_patterns:
              key: url.path
              included:
                - /rolldice
            sampler:
              always_off:
          - sampler:
              parent_threshold:
                root:
                  probability:
                    ratio: 1.0
```

#### Use the rules with your application

Rules are evaluated in order. The first matching rule selects the sampler. Patterns are case-sensitive. Use `/rolldice/*` to match paths below `/rolldice/`. Refer to the [upstream rule-based sampler configuration reference](https://opentelemetry.io/docs/specs/otel-config/types/#experimentalcomposablerulebasedsampler) for other conditions.

Both examples use the [stable HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/), including `url.path`. With Flask and its instrumentation installed, opt in to those conventions when starting the application:

```sh
OTEL_SEMCONV_STABILITY_OPT_IN=http OTEL_CONFIG_FILE=edot-python-config.yaml opentelemetry-instrument flask run
```

Sampling runs when the span is created. Rules can only inspect attributes supplied at that point. Attributes added later, such as the HTTP response status code, cannot affect this decision.

#### Exclude messaging spans by destination

```{applies_to}
product:
  edot_python: preview 1.20.0
```

To drop messaging spans for the `orders` queue or topic, replace `tracer_provider.sampler` with the `sampler` block below. Start copying at `sampler:` and keep the other `tracer_provider` settings. This replaces the `/rolldice` rule from [Exclude spans regardless of parent context](#exclude-spans-regardless-of-parent-context) with a destination rule. The rule runs before `parent_threshold`, so it also drops matching spans that have a sampled parent.

```yaml
  ... # Keep existing sampler rules.
  sampler:
    composite/development:
      rule_based:
        rules:
          - attribute_patterns:
              key: messaging.destination.name
              included:
                - orders
            sampler:
              always_off:
          - sampler:
              parent_threshold:
                root:
                  probability:
                    ratio: 1.0
```

Use the destination attribute your instrumentation supplies at span creation. Some instrumentations use `messaging.destination` instead of `messaging.destination.name`. Refer to the [messaging span semantic conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/).

### Differences from environment-based configuration

This example preserves the settings in the preceding section, with these limitations:

- Cloud detector selection is manual, as earlier on this page.
- The declarative loader creates the upstream composite sampler instead of the EDOT `DefaultSampler` wrapper. Initial sampling works, but central configuration cannot update the sampling rate.
- Exporters use the upstream user-agent because declarative construction bypasses EDOT exporter customization.
- [Span naming](#span-naming) options are not available, from environment variables or central configuration, because declarative construction bypasses the EDOT span processor that applies them.

Continue using EDOT's `opentelemetry-instrument` startup path to retain EDOT's instrumentation setup and runtime-metric filtering. Calling the upstream `configure_sdk()` function directly does not run that setup.

### Upstream SDK compatibility

This configuration requires EDOT Python. A clean upstream OpenTelemetry SDK installation with the `opentelemetry-configuration` package installed accepts the file's schema, but is missing the `process_runtime` and `telemetry_distro` resource detectors supplied by EDOT.
Cloud and container detectors require their respective packages to be installed.

## Configuration options

Because the {{edot}} Python is an extension of OpenTelemetry Python, it supports both:

* [General OpenTelemetry configuration options](#opentelemetry-configuration-options)
* [Specific configuration options that are only available in EDOT Python](#configuration-options-only-available-in-edot-python)

## Central configuration

```{applies_to}
serverless: unavailable
stack: preview 9.1
product:
  edot_python: preview 1.4.0
```

APM Agent Central Configuration lets you configure EDOT Python instances remotely, see [Central configuration docs](opentelemetry://reference/central-configuration.md) for more details.

### Turn on central configuration

To activate central configuration, set the `ELASTIC_OTEL_OPAMP_ENDPOINT` environment variable to the OpAMP server endpoint.

```sh
export ELASTIC_OTEL_OPAMP_ENDPOINT=http://localhost:4320/v1/opamp
```

To deactivate central configuration, remove the `ELASTIC_OTEL_OPAMP_ENDPOINT` environment variable and restart the instrumented application.

### Central configuration authentication

```{applies_to}
serverless: unavailable
stack: preview 9.1
product:
  edot_python: preview 1.10.0
```

If the OpAMP server is configured to require authentication set the `ELASTIC_OTEL_OPAMP_HEADERS` environment variable.

```sh
export ELASTIC_OTEL_OPAMP_HEADERS="Authorization=ApiKey an_api_key"
```

### Configure mTLS for Central configuration

```{applies_to}
serverless: unavailable
stack: preview 9.1
product:
  edot_python: preview 1.10.0
```

If the OpAMP Central configuration server requires mutual TLS to encrypt data in transit you need to set the following environment variables:

- `ELASTIC_OTEL_OPAMP_CERTIFICATE`: The path to a trusted PEM certificate used to verify the server’s TLS credentials. You can also use this setting for a self-signed server certificate.
- `ELASTIC_OTEL_OPAMP_CLIENT_CERTIFICATE`: Client certificate/chain trust for clients private key path to use in mTLS communication in PEM format.
- `ELASTIC_OTEL_OPAMP_CLIENT_KEY`: Client private key path to use in mTLS communication in PEM format.

```sh
export ELASTIC_OTEL_OPAMP_CERTIFICATE=/path/to/rootCA.pem
export ELASTIC_OTEL_OPAMP_CLIENT_CERTIFICATE=/path/to/client.pem
export ELASTIC_OTEL_OPAMP_CLIENT_KEY=/path/to/client-key.pem
```

### Central configuration settings

You can modify the following settings for EDOT Python through APM Agent Central Configuration:

| Settings      | Description                                  | Type    | Versions |
|---------------|----------------------------------------------|---------|---------|
| Logging level | Configure EDOT Python agent logging level.   | Dynamic | {applies_to}`stack: preview 9.1` <br> {applies_to}`edot_python: preview 1.4.0` |
| Sampling rate | Configure EDOT Python tracing sampling rate. | Dynamic | {applies_to}`stack: preview 9.2` <br> {applies_to}`edot_python: preview 1.7.0` |
| Deactivate instrumentations | Configure EDOT Python to deactivate tracers for specific instrumentations, supports globbing. Refer to [EDOT Python Supported technologies](/reference/edot-python/supported-technologies.md) for the names of the tracers. | Dynamic | {applies_to}`stack: preview 9.4` <br> {applies_to}`edot_python: preview 1.12.0` |
| Use path as entry span name (`use_path_as_entry_span_name`) | Name HTTP server entry spans that have no route using the URL path. Refer to [Use path as entry span name](#use-path-as-entry-span-name). | Dynamic | {applies_to}`stack: preview 9.7` <br> {applies_to}`edot_python: preview 1.20.0` |
| Entry span name groups (`entry_span_name_groups`) | Rename entry spans that match wildcard patterns. Refer to [Entry span name groups](#entry-span-name-groups). | Dynamic | {applies_to}`stack: preview 9.7` <br> {applies_to}`edot_python: preview 1.20.0` |

Dynamic settings can be changed without having to restart the application.

### OpenTelemetry configuration options

EDOT Python supports all configuration options listed in the [OpenTelemetry General SDK Configuration documentation](https://opentelemetry.io/docs/languages/sdk-configuration/general/) and [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python).

#### TLS configuration for OTLP endpoint

To secure the connection to the OTLP endpoint using TLS, you can configure the following environment variables:

| Option | Description |
|---|---|
| `OTEL_EXPORTER_OTLP_CERTIFICATE` | The path to a trusted PEM certificate used to verify the server’s TLS credentials. You can also use this setting for a self-signed server certificate. |
| `OTEL_EXPORTER_OTLP_CLIENT_CERTIFICATE` | Client certificate/chain trust for clients private key path to use in mTLS communication in PEM format. |
| `OTEL_EXPORTER_OTLP_CLIENT_KEY` | Client private key path to use in mTLS communication in PEM format. |

Signal-specific variants are also supported: `OTEL_EXPORTER_OTLP_{TRACES,METRICS,LOGS}_CERTIFICATE`, `OTEL_EXPORTER_OTLP_{TRACES,METRICS,LOGS}_CLIENT_CERTIFICATE`, and `OTEL_EXPORTER_OTLP_{TRACES,METRICS,LOGS}_CLIENT_KEY`.

For more details, refer to the [OpenTelemetry OTLP Exporter documentation](https://opentelemetry.io/docs/specs/otel/protocol/exporter/).

#### Logs

```{applies_to}
product:
  edot_python: preview 1.12.0
```

Instrument Python `logging` module to format and forward logs in OTLP format is handled by the `opentelemetry-instrumentation-logging` package and enabled by default. You can deactivate it using an environment variable:

```sh
export OTEL_PYTHON_LOG_AUTO_INSTRUMENTATION=false
```

Refer to [opentelemetry-instrumentation-logging documentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/logging/logging.html) for more configuration options.

:::{note}
{applies_to}`edot_python: ga 1.0.0-1.11.0`

On earlier versions the `logging` module instrumentation was available in the `opentelemetry-sdk` package, turned off by default and gated under a configuration environment variable:

```sh
export OTEL_PYTHON_LOGGING_AUTO_INSTRUMENTATION_ENABLED=true
```
:::

#### HTTP headers capture

You can capture HTTP headers as span attributes on both client and server HTTP instrumentations according to [HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http-spans/). Refer to [`http.request.header.<key>`](https://opentelemetry.io/docs/specs/semconv/registry/attributes/http/#http-request-header) and [`http.response.header.<key>`](https://opentelemetry.io/docs/specs/semconv/registry/attributes/http/#http-response-header) attributes.

##### server

```{applies_to}
product:
  edot_python: preview 1.11.0
```

To define which HTTP headers you want to capture, provide a comma-separated list
of HTTP header names through the environment variables
`OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_REQUEST` and
`OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_RESPONSE`, for example:

```sh
export OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_REQUEST="Accept-Encoding,User-Agent,Referer"
export OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_RESPONSE="Last-Modified,Content-Type"
```

These configuration options are supported by the following HTTP server instrumentations:

- Aiohttp-server
- ASGI
- Django
- Falcon
- FastAPI
- Flask
- Pyramid
- Starlette
- Tornado
- WSGI

##### client

```{applies_to}
product:
  edot_python: preview 1.12.0
```

To define which HTTP headers you want to capture, provide a comma-separated list
of HTTP header names through the environment variables
`OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_REQUEST` and
`OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_RESPONSE`, for example:

```sh
export OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_REQUEST="Accept-Encoding,User-Agent,Referer"
export OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_RESPONSE="Last-Modified,Content-Type"
```

These configuration options are supported by the following HTTP client instrumentations:

- Aiohttp-client
- httpx
- requests
- urllib
- urllib3

##### Sanitization of captured headers

```{applies_to}
product:
  edot_python: preview 1.11.0
```

Some headers might contain sensitive data such as personally identifiable information (PII), session keys, passwords, and so on. To avoid storing this data, OpenTelemetry Python provides a sanitization system through the `OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SANITIZE_FIELDS`
environment variable.
Set the environment variable to a comma delimited list of HTTP header names to be sanitized. You can use regular expressions.
All header names are matched in a case-insensitive manner.

This example replaces the values of the `set-cookie` header and headers such as `session-id` that matches the provided regular expression with `[REDACTED]` in the span:

```sh
export OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SANITIZE_FIELDS=".*session.*,set-cookie"
```

#### OpenTelemetry SDK metrics

```{applies_to}
product:
  edot_python: preview 1.14.0
```

[OpenTelemetry SDK metrics](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/) are not enabled by default, you can enable them setting the `OTEL_PYTHON_SDK_INTERNAL_METRICS_ENABLED` environment variable to `true`:

```sh
export OTEL_PYTHON_SDK_INTERNAL_METRICS_ENABLED=true
```

#### Differences from OpenTelemetry Python

EDOT Python uses different defaults than OpenTelemetry Python for the following configuration options:

| Option | EDOT Python default | OpenTelemetry Python default | Notes |
|---|---|---|---|
| `OTEL_EXPERIMENTAL_RESOURCE_DETECTORS` | `process_runtime,os,telemetry_distro,service_instance,containerid,gcp_resource_detector,aws_ec2,aws_ecs,aws_elastic_beanstalk,azure_app_service,azure_vm,otel` | `service_instance,otel` | |
| `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE` | `delta` | `cumulative` | |
| `OTEL_LOG_LEVEL` | `warn` | | {applies_to}`edot_python: ga 1.9.0` |
| `OTEL_METRICS_EXEMPLAR_FILTER` | `always_off` | `trace_based` | |
| `OTEL_TRACES_SAMPLER` | `experimental_composite_parentbased_traceidratio` | `parentbased_always_on` | {applies_to}`edot_python: ga 1.10.0`<br><br>The EDOT Python default was previously `parentbased_traceidratio` {applies_to}`edot_python: ga 1.5-1.9` |
| `OTEL_TRACES_SAMPLER_ARG` | `1.0` | | {applies_to}`edot_python: ga 1.6.0`|

:::{note}
`OTEL_EXPERIMENTAL_RESOURCE_DETECTORS` cloud resource detectors are dynamically set. When running in a Kubernetes Pod it will be set to `process_runtime,os,telemetry_distro,service_instance,gcp_resource_detector,aws_eks,otel`.
:::

:::{note}
`OTEL_LOG_LEVEL` accepts the following levels: `trace`, `debug`, `info`, `warn`, `error`, `fatal`, `off`.
:::

### Configuration options only available in EDOT Python

`ELASTIC_OTEL_` options are specific to Elastic and will always live in EDOT Python include the following.

| Option(s) | Default | Description |
|---|---|---|
| `ELASTIC_OTEL_SYSTEM_METRICS_ENABLED` | `false` | When set to `true`, sends *system namespace* metrics. |
| `ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME` | `false` | {applies_to}`edot_python: preview 1.20.0` When set to `true`, names HTTP server entry spans that have no route using the URL path. For details, refer to [Use path as entry span name](#use-path-as-entry-span-name). |
| `ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS` | (not set) | {applies_to}`edot_python: preview 1.20.0` Comma-separated list of wildcard patterns. An entry span whose name matches a pattern is renamed to that pattern. For details, refer to [Entry span name groups](#entry-span-name-groups). |

## Span naming

```{applies_to}
product:
  edot_python: preview 1.20.0
```

EDOT Python can rename entry spans when they end. An entry span has no parent or has a remote parent. Elastic shows entry spans as transactions.

### Use path as entry span name

According to [HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/#name) HTTP server spans are named `{method} {route}` when the instrumentation provides a route. When it does not, the span name can be only the HTTP method, such as `GET`.

Set `ELASTIC_OTEL_USE_PATH_AS_ENTRY_SPAN_NAME` to `true` to name those entry spans `{method} {path}`, for example `GET /users/42/cart`. The path comes from the `url.path` attribute, or from the `http.target` attribute without its query string. Spans with any other name are not modified.

Because paths often contain identifiers, this can create many distinct span names. Use [entry span name groups](#entry-span-name-groups) to consolidate them.

### Entry span name groups

Set `ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS` to a comma-separated list of wildcard patterns. When an entry span ends, EDOT Python compares its name with each pattern in order and renames the span to the first pattern that matches. Grouping runs after [use path as entry span name](#use-path-as-entry-span-name).

For example, `ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS="GET /users/*/cart"` renames both `GET /users/42/cart` and `GET /users/73/cart` to `GET /users/*/cart`.

Patterns follow these rules:

- A pattern matches the whole span name. Matching is case-sensitive.
- `*` matches zero or more characters, including `/` and spaces. `?` matches exactly one character.
- Every other character matches only itself. There is no escape syntax.
- Spaces, tabs, and line breaks at the start and end of each pattern are removed.

Put more specific patterns first. For example, with `GET /users/*,GET /users/*/cart`, the first pattern also matches `GET /users/42/cart`, so the second pattern never applies.

Grouping changes only the span name. The original name can remain in span attributes, logs, and metrics, so grouping doesn't remove sensitive data.

You can change both options at runtime through [central configuration](#central-configuration-settings). Removing `use_path_as_entry_span_name` from central configuration restores its default value. Removing `entry_span_name_groups` restores the value of `ELASTIC_OTEL_ENTRY_SPAN_NAME_GROUPS`. To turn off grouping centrally when the environment variable is set, set `entry_span_name_groups` to `,`.

Neither option is available with [declarative configuration](#declarative-configuration).

## Declarative instrumentation

```{applies_to}
product:
  edot_python: preview 1.21.0
```

Use declarative instrumentation with CPython 3.12 or later to create internal spans for selected functions or methods.
Install the `config` extra and add the following block to your [declarative configuration file](#declarative-configuration).

```yaml
instrumentation/development:
  python:
    declarative_instrumentation:
      targets:
        "orders.checkout:OrderService.checkout*":
          events: [CALL, RETURN]
          capture_args: [item_count]
```

Set `OTEL_CONFIG_FILE` to the configuration file path and start the application with `opentelemetry-instrument`.
Add `declarative_instrumentation` to the comma-separated `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS` list to skip the duplicate activation by the CLI.
The YAML loader activates declarative instrumentation using the targets above.

Use `module:function` for a function or `module:Class.method` for a method.
A `*` in the method name matches multiple methods, including inherited methods.
Declarative instrumentation imports the configured modules at startup, so use trusted configuration.

For decorators that expose `__wrapped__`, instrumentation traces the original Python function.
Argument names, return values, and span duration refer to that function.
Instrumentation skips nested functions, including wrappers that don't expose the original function, because multiple functions can share their code.

Instance and class method targets match the configured class and its subclasses.
If several targets match the same implementation, the first configured class in Python's method resolution order determines the span name and capture settings.
For example, targeting `orders:OrderView.dispatch` excludes sibling views that inherit the same `dispatch` method.
Static methods have no receiver, so calls through any class that shares the implementation can produce spans.

Configuring a function also traces calls through its aliases.
For example, if `orders` defines `process_payment = checkout`, targeting `orders:checkout` produces spans named `orders:checkout` for calls to either name.
If you configure both names, the SDK uses the first target's span name and capture settings, ignores the duplicate, and logs a warning.

Omitting `events` or setting `events: []` turns off tracing for that target.
`CALL` captures the selected parameters as `declarative_instrumentation.argument.<name>` attributes.
By default, the SDK captures no arguments. It ignores `capture_args` unless `events` includes `CALL`.
Use `"capture_args": ["*"]` to capture all parameters with supported OpenTelemetry attribute values.
`RETURN` adds the result as `declarative_instrumentation.return_value` when the function returns normally.
Selecting either event or both creates one span per invocation.
If an exception escapes the function, the SDK ends the span without a return value attribute.

### Supported argument and return values

Declarative instrumentation can capture `None`, strings, bytes, booleans, floating-point numbers, and integers in the signed 64-bit range (`-2**63` through `2**63 - 1`, inclusive).
It also supports nested sequences, such as lists and tuples, and mappings with string keys, such as dictionaries.

If a value contains an unsupported object, an out-of-range integer, a mapping with a non-string key, or a circular reference, the SDK omits the entire attribute.
For example, if `items` contains a list of custom `Order` objects, the SDK skips `declarative_instrumentation.argument.items` and still captures other selected arguments with supported values.

Choose arguments and return values carefully. Nested values can contain sensitive data, such as credentials or personal information.

### Change declarative instrumentation at runtime

[Central configuration](#central-configuration-settings) can turn on declarative instrumentation without local targets.
Set `declarative_instrumentation` to a target map or a JSON string containing that map.
For example, the following central configuration captures only the return value of `checkout`.

```json
{
  "declarative_instrumentation": {
    "orders.checkout:OrderService.checkout": {"events": ["RETURN"]}
  }
}
```

The central map replaces all local targets and can select new functions, events, and arguments.
Applying an update can import application modules and export sensitive data.
Restrict access to central configuration to trusted administrators.

Set `declarative_instrumentation` to `{}` to turn off all targets.
Remove the option to restore the local targets or turn off tracing if there are no local targets.
Changes apply to subsequent calls. Calls already in progress finish with their original settings.
If the SDK can't validate or apply the map, it reports the failure and keeps the previous settings.

## LLM settings

LLM instrumentations implement the following configuration options:

| Option                                                | default | description               |
|-------------------------------------------------------|---------|:--------------------------|
| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT`  | `false`| If set to `true`, enables the capturing of request and response content in the log events outputted by the agent.


## Prevent logs export

To prevent logs from being exported, set `OTEL_LOGS_EXPORTER` to `none`. However, application logs might still be gathered and exported by the Collector through the `filelog` receiver.

To prevent application logs from being collected and exported by the Collector, refer to [Exclude paths from logs collection](elastic-agent://reference/edot-collector/config/configure-logs-collection.md#exclude-logs-paths).
