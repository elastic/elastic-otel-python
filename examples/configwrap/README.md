# Trace Flask helper methods with ConfigWrap

This example uses declarative configuration to trace two helper methods called by a Flask route. It exports spans to the terminal.

From the repository root, create an environment with CPython 3.12 or later and install the distro from this checkout:

```sh
python3.12 -m venv .venv-configwrap
source .venv-configwrap/bin/activate
python -m pip install -e '.[config]' flask 'opentelemetry-instrumentation-flask==0.66b2'
```

Run the Flask app:

```sh
cd examples/configwrap
PYTHONPATH="$PWD" \
  OTEL_CONFIG_FILE="$PWD/otel-config.yaml" \
  OTEL_PYTHON_DISABLED_INSTRUMENTATIONS=configwrap,flask \
  opentelemetry-instrument python -m flask --app app run
```

The YAML file activates Flask instrumentation and ConfigWrap. The environment variable in the startup command skips duplicate activation by the CLI.

From another terminal, make a request:

```sh
curl http://127.0.0.1:5000/checkout/3
```

The response contains `{"item_count":3,"total_cents":5997}`. The Flask terminal prints a server span and two child spans with kind `INTERNAL`:

| Span | Captured attributes |
| --- | --- |
| `app:OrderService.checkout_total` | `configwrap.argument.item_count` is `3`, `configwrap.argument.unit_price_cents` is `1999`, and `configwrap.return_value` is `5997`. |
| `app:OrderService.checkout_summary` | `configwrap.argument.item_count` is `3`, `configwrap.argument.total_cents` is `5997`, and `configwrap.return_value` contains the response. |
