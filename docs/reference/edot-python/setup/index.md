---
navigation_title: Setup
description: Learn how to set up and configure the Elastic Distribution of OpenTelemetry (EDOT) Python to instrument your application or service.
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

# Set up the EDOT Python agent

Learn how to set up the {{edot}} (EDOT) Python in various environments, including Kubernetes and others.

Follow these steps to get started.

:::{agent-skill}
:url: https://github.com/elastic/agent-skills/tree/main/skills/observability/onboarding

Use this skill to instrument Python services with EDOT for tracing, metrics, and logs.
:::

:::{warning}
Avoid using the Python SDK alongside any other APM agent, including Elastic APM agents. Running multiple agents in the same application process may lead to conflicting instrumentation, duplicate telemetry, or other unexpected behavior.
:::

::::::{stepper}

::::{step} Install the distribution
Install EDOT Python by running pip:

```bash
pip install elastic-opentelemetry
```
::::

::::{step} Install the available instrumentation
EDOT Python doesn't install any instrumentation package by default. Instead, it relies on the `edot-bootstrap` command to scan the installed packages and install the available instrumentation. The following command installs all the instrumentations available for libraries installed in your environment:

```bash
edot-bootstrap --action=install
```

:::{note}
Add this command every time you deploy an updated version of your application. Also add it to your container image build process.
:::
::::

::::{step} Configure EDOT Python
Set the following `OTEL_*` environment variables in the environment where your application runs. This is the minimum configuration for zero-code instrumentation:

```bash
export OTEL_SERVICE_NAME="<service-name>"
export OTEL_RESOURCE_ATTRIBUTES="deployment.environment.name=<environment-name>"
export OTEL_EXPORTER_OTLP_ENDPOINT="<otlp-endpoint-url>"
export OTEL_EXPORTER_OTLP_HEADERS="Authorization=ApiKey <api-key>"
```

* `OTEL_SERVICE_NAME`: The name of your service. This makes it easier to recognize your application when reviewing data sent to Elastic. If you also set `service.name` in `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SERVICE_NAME` takes precedence.
* `OTEL_RESOURCE_ATTRIBUTES`: A comma-separated list of `key=value` resource attributes. Use it to set `deployment.environment.name`, so you can tell data from different environments apart.
* `OTEL_EXPORTER_OTLP_ENDPOINT`: The full URL of the endpoint that receives your data.
* `OTEL_EXPORTER_OTLP_HEADERS`: A comma-separated list of `key=value` pairs that EDOT Python adds to the headers of every request. Use it for authentication information.
* `OTEL_EXPORTER_OTLP_HEADERS`: A comma-separated list of `key=value` pairs added to the headers of every request. This is typically used for authentication information.

If your application sends data to {{agent}} configured as an OTel Collector on the same host, you can skip `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS`. EDOT Python sends data over gRPC to `localhost:4317` by default, so the Collector must listen on that port.

To find the endpoint and API key values for your deployment, refer to the [Observability quickstart](docs-content://solutions/observability/get-started/opentelemetry/quickstart/index.md).
::::

::::{step} Run EDOT Python
Wrap your service invocation with `opentelemetry-instrument`, which is the wrapper that provides automatic instrumentation. For example, a web service running with gunicorn might look like this:

```bash
opentelemetry-instrument gunicorn main:app
```
::::

::::{step} Confirm that EDOT Python is working
To confirm that EDOT Python has successfully connected to Elastic:

1. Go to **Observability** → **Applications** → **Service Inventory**
2. Find the name of the service to which you just added EDOT Python. It can take several minutes after initializing EDOT Python for the service to show up in this list.
3. Select the name in the list to see trace data.

:::{note}
There might be no trace data to visualize unless you have invoked your application since initializing EDOT Python.
:::
::::

::::::

## Troubleshooting

For help with common setup issues, refer to the [EDOT Python troubleshooting guide](docs-content://troubleshoot/ingest/opentelemetry/edot-sdks/python/index.md).
