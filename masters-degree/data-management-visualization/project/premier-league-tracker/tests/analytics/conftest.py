from __future__ import annotations


def pytest_configure(config):
    config.addinivalue_line("markers", "dq_id(rule_id): DQ rule in contracts/dq-rules.yaml that this test implements")
