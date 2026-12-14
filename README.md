# Camly for Python

Ask your cameras questions in plain words, and get a structured answer back.
No computer-vision model to train, no GPU, no dependency to install.

```python
from camly import Camly

camly = Camly()  # reads CAMLY_API_KEY
run = camly.check("exit.jpg", "Is the marked fire exit blocked?")
print(run["result"]["flagged"], run["result"]["description"])
```

## Install

```bash
pip install git+https://github.com/o-messai/camly-python
```

Python 3.8+, standard library only.

## Get a key

Sign up at [platform.camly.ai](https://platform.camly.ai): every new organisation gets €5 of trial
credit, no card. Create a key on the Keys page, then:

```bash
export CAMLY_API_KEY=cmly_sk_test_...   # test keys answer without charging
```

## What you can ask

| Type | Example | You get |
|---|---|---|
| `event` | "Is the garage door open?" | `flagged` yes/no, `confidence`, `description` |
| `detect` | `classes=["person", "forklift"]` | `regions` with labels and boxes |
| `measure` | "Fill level of the barrel, in %" | `measurement` value, `condition_met` |
| `read` | "The number on the container door" | `text`, and `matched` when you give `expect` |
| `tracker` | "The red delivery van" | where it is, picture after picture |

```python
camly.check("door.jpg", "Is there a parcel on the doormat?")
camly.detect("yard.jpg", ["person", "car", "bicycle"])
camly.read("container.jpg", "The number painted on the container door")
camly.runs.create(config={"type": "measure", "question": "How full is the scrap barrel?",
                         "measure": {"variable": "level", "unit": "%"}}, image="barrel.jpg")
```

## Watch a camera, get called back

```python
cam = camly.cameras.create("Front door")
agent = camly.agents.create("Parcel", {"type": "event", "question": "Is there a parcel on the doormat?"})
camly.webhook_endpoints.create("https://example.com/camly")
camly.monitors.create("Parcel watch", camera=cam["id"], agent=agent["id"])

camly.cameras.send_frame(cam["id"], "frame.jpg")   # from your Pi, ESP32 gateway or script
```

Check deliveries on your server:

```python
from camly import verify_webhook

event = verify_webhook(request.body, request.headers["Camly-Signature"], ENDPOINT_SECRET)
```

## Search the past

```python
lb = camly.cameras.lookback(cam["id"], "2026-12-14T08:00:00Z", "2026-12-14T12:00:00Z",
                            config={"type": "event", "question": "Did a delivery van stop at the gate?"})
print(camly.lookbacks.wait(lb["id"])["result"])
```

## Anything else

Every endpoint in the [API reference](https://platform.camly.ai/docs/reference) is one call away:

```python
camly.request("GET", "/v1/incidents", params={"status": "open"})
```

Errors raise `camly.CamlyError` with `status`, `code`, `message` and `request_id`.
Rate limits and server errors are retried twice.

## Links

- Docs: https://platform.camly.ai/docs
- Examples (Raspberry Pi, ESP32-CAM, n8n): https://github.com/o-messai/camly-examples
- Contact: contact@camly.ai

MIT licence.
