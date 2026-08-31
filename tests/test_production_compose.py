"""验证 Chem World 前后端生产容器都不能无上限占用中台资源。"""

from pathlib import Path

import yaml


def test_all_services_have_resource_boundaries() -> None:
    """API 和 Web 必须共同进入业务 cgroup 并具备单体限额。"""

    path = Path(__file__).parents[1] / "docker-compose.prod.yml"
    services = yaml.safe_load(path.read_text(encoding="utf-8"))["services"]

    assert set(services) == {"api", "web"}
    for service in services.values():
        assert service["cgroup_parent"] == "cleer-workloads.slice"
        assert service["mem_limit"]
        assert int(service["pids_limit"]) > 0
