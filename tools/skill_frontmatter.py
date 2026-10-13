"""Actual YAML validation shared by all distribution entrypoints (build-time only)."""
import json
import re
import yaml

def quoted_scalar(value):
    if not isinstance(value, str):
        raise ValueError("Skill scalar must be a string")
    return json.dumps(value, ensure_ascii=False)

def validate_skill(text, expected_name=None):
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
    if not match:
        raise ValueError("Skill must start with YAML frontmatter")
    try:
        meta = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        raise ValueError("Invalid Skill YAML frontmatter") from exc
    if not isinstance(meta, dict):
        raise ValueError("Skill frontmatter must be a mapping")
    name, description = meta.get("name"), meta.get("description")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name)>64:
        raise ValueError("Invalid Skill name")
    if expected_name is not None and name != expected_name:
        raise ValueError("Single-root folder and Skill name disagree")
    if not isinstance(description, str) or not description.strip() or len(description)>1024:
        raise ValueError("Invalid Skill description")
    return meta
