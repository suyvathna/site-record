"""Tests for the optional project config (decision 0009)."""

import pytest

from site_record.project_config import ConfigError, ProjectConfig, load_config, parse_config


def test_no_config_means_no_tags_and_no_errors():
    cfg = load_config(None)
    assert cfg == ProjectConfig()
    assert cfg.role("user1") is None and cfg.party_type("user1") is None and cfg.party_label(None) is None


def test_any_number_of_parties_and_partial_tags():
    cfg = parse_config({
        "parties": {"A Co": "contractor", "B Co": "Engineer", "C Co": "employer", "D Co": "subcontractor"},
        "senders": {
            "u1": {"party": "A Co", "role": "site_engineer"},
            "u2": {"party": "B Co"},          # party only
            "u3": {"role": "foreman"},        # role only
        },
    })
    assert cfg.parties["B Co"] == "engineer"   # case doesn't matter
    assert cfg.party_label("u1") == "A Co (contractor)" and cfg.role("u1") == "site_engineer"
    assert cfg.party_type("u2") == "engineer" and cfg.role("u2") is None
    assert cfg.party_type("u3") is None and cfg.role("u3") == "foreman"
    assert cfg.tag("not-listed").party is None   # untagged is normal


def test_older_roles_table_still_read():
    cfg = parse_config({"roles": {"u1": "site_engineer"}})
    assert cfg.role("u1") == "site_engineer" and cfg.party_type("u1") is None


@pytest.mark.parametrize("data, says", [
    ({"parties": {"A": "boss"}}, "use one of"),
    ({"senders": {"u1": {"party": "Nobody"}}}, "not listed under [parties]"),
    ({"senders": {"u1": "foreman"}}, "must look like"),
    ({"senders": {"u1": {"rol": "foreman"}}}, "unknown key"),
])
def test_mistakes_are_reported_clearly(data, says):
    with pytest.raises(ConfigError, match=says.replace("[", r"\[").replace("]", r"\]")):
        parse_config(data)


def test_example_file_loads():
    from pathlib import Path
    cfg = load_config(Path(__file__).parents[1] / "config" / "project.example.toml")
    assert cfg.parties and cfg.senders
