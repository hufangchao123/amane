"""文档里的 compose 样例必须与 `deploy/docker-compose.yml` 保持一致。

这类「README / 部署指南里贴的 compose」最容易落后于实际样例：改了 `image:`、
删了 `user:`、加了环境变量，却忘了同步另一处，用户照着抄就会踩坑。
这里把三处样例解析出来，按关键字段逐项比对。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "deploy" / "docker-compose.yml"
DOCS = [ROOT / "README.md", ROOT / "docs" / "部署指南.md"]

_YAML_BLOCK = re.compile(r"```ya?ml\n(.*?)```", re.DOTALL)


def _normalize_environment(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return {str(k): v for k, v in raw.items()}
    result: dict[str, Any] = {}
    for item in raw or []:
        key, _, value = str(item).partition("=")
        result[key] = value
    return result


def _container_paths(volumes: Any) -> list[str]:
    paths = []
    for entry in volumes or []:
        parts = str(entry).split(":")
        if len(parts) >= 2:
            paths.append(parts[1])
    return paths


def _facets(service: dict[str, Any]) -> dict[str, Any]:
    return {
        "image": service.get("image"),
        "container_name": service.get("container_name"),
        "network_mode": service.get("network_mode"),
        "ports": [str(p) for p in service.get("ports") or []],
        "volumes": _container_paths(service.get("volumes")),
        "environment": _normalize_environment(service.get("environment")),
    }


def _load(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _doc_samples(path: Path) -> list[tuple[int, dict[str, Any]]]:
    found = []
    for index, block in enumerate(_YAML_BLOCK.findall(path.read_text(encoding="utf-8"))):
        if "services:" not in block:
            continue
        data = yaml.safe_load(block)
        service = (data or {}).get("services", {}).get("amane")
        if isinstance(service, dict):
            found.append((index, service))
    return found


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.name)
def test_doc_compose_samples_match_the_real_file(doc: Path) -> None:
    expected = _facets(_load(SAMPLE)["services"]["amane"])
    samples = _doc_samples(doc)
    assert samples, f"{doc.name} 里找不到 compose 样例"

    for index, service in samples:
        actual = _facets(service)
        for key, want in expected.items():
            if key == "volumes":
                # 文档里的宿主路径是占位符，只比对容器内路径
                assert actual["volumes"] == want, (
                    f"{doc.name} 第 {index + 1} 个 yaml 块的 volumes 容器内路径与样例不一致"
                )
            elif key == "environment":
                missing = set(want) - set(actual["environment"])
                extra = set(actual["environment"]) - set(want)
                assert not missing, f"{doc.name} 第 {index + 1} 个 yaml 块缺少环境变量: {sorted(missing)}"
                assert not extra, f"{doc.name} 第 {index + 1} 个 yaml 块多出环境变量: {sorted(extra)}"
            else:
                assert actual[key] == want, (
                    f"{doc.name} 第 {index + 1} 个 yaml 块的 {key} 与样例不一致: {actual[key]!r} != {want!r}"
                )
