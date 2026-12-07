"""Print the JSON schema of every message, for `npm run types` in client/."""

import json

from pydantic import TypeAdapter

from app.messages import ClientMessage, ServerMessage

definitions = {}
properties = {}
for name, union, mode in (("ClientMessage", ClientMessage, "validation"), ("ServerMessage", ServerMessage, "serialization")):
    schema = TypeAdapter(union).json_schema(mode=mode, ref_template="#/definitions/{model}")
    models = schema.pop("$defs")
    if mode == "serialization":
        # The server always sends every field, even those with defaults.
        for model in models.values():
            model["required"] = list(model["properties"])
    definitions |= models
    schema.pop("discriminator")
    definitions[name] = schema
    properties[name] = {"$ref": f"#/definitions/{name}"}


def tidy(node):
    """Remove titles: each field's would become a pointless named type."""
    if isinstance(node, dict):
        if isinstance(node.get("title"), str):
            del node["title"]
        for value in node.values():
            tidy(value)
    elif isinstance(node, list):
        for value in node:
            tidy(value)


tidy(definitions)
for definition in definitions.values():
    if definition.get("type") == "object":
        definition["additionalProperties"] = False
print(json.dumps({"title": "Messages", "type": "object", "properties": properties, "definitions": definitions}))
