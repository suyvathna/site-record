"""
Optional per-project settings: who is who in the Telegram group.

Everything here is optional (decision 0009). With no config file at all the
pipeline still runs and a sender is just their Telegram name. Tags only add
precision where it matters, mainly for the delay register: an instruction
from the Engineer can found a claim, the contractor's own planning can't.

A group can hold any number of companies, and many members have no real
role, so:

    [parties]                     # optional: any number of companies
    "Builder Co" = "contractor"
    "Consult Co" = "engineer"

    [senders]                     # optional: tag only the people who matter
    user123 = { party = "Builder Co", role = "site_engineer" }
    user456 = { party = "Consult Co" }
    user789 = { role = "foreman" }

Anyone not listed is untagged, which is normal, not an error.

The older form `[roles]  user123 = "site_engineer"` is still read (role only).
"""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

# Party types, following the FIDIC parties plus the common extras on site.
PARTY_TYPES = ("employer", "engineer", "contractor", "subcontractor", "supplier", "consultant", "other")


class ConfigError(ValueError):
    """The config file has a mistake the user must fix (message says where)."""


@dataclass(frozen=True)
class SenderTag:
    party: str | None = None   # company name as written under [parties], e.g. "Builder Co"
    role: str | None = None    # job on site, e.g. "site_engineer"


@dataclass
class ProjectConfig:
    project_code: str | None = None
    project_name: str | None = None
    timezone: str = "Asia/Phnom_Penh"
    parties: dict[str, str] = field(default_factory=dict)       # company -> party type
    senders: dict[str, SenderTag] = field(default_factory=dict)  # sender id -> tag

    def tag(self, sender_id: str | None) -> SenderTag:
        """The sender's tag, or an empty tag for anyone not listed."""
        return self.senders.get(sender_id or "", SenderTag())

    def role(self, sender_id: str | None) -> str | None:
        return self.tag(sender_id).role

    def party_type(self, sender_id: str | None) -> str | None:
        """'engineer', 'contractor'... or None when the sender has no party."""
        party = self.tag(sender_id).party
        return self.parties.get(party) if party else None

    def party_label(self, sender_id: str | None) -> str | None:
        """'Builder Co (contractor)' for display, or None."""
        party = self.tag(sender_id).party
        return f"{party} ({self.parties[party]})" if party else None


def parse_config(data: dict, source: str = "config") -> ProjectConfig:
    """Build and check a ProjectConfig from an already-parsed TOML dict."""
    parties: dict[str, str] = {}
    for name, ptype in data.get("parties", {}).items():
        if not isinstance(ptype, str) or ptype.lower() not in PARTY_TYPES:
            raise ConfigError(f"{source}: [parties] {name} = {ptype!r}; use one of {', '.join(PARTY_TYPES)}")
        parties[name] = ptype.lower()

    senders: dict[str, SenderTag] = {}
    for sid, role in data.get("roles", {}).items():  # older form: role only
        senders[sid] = SenderTag(role=str(role))
    for sid, entry in data.get("senders", {}).items():
        if not isinstance(entry, dict):
            raise ConfigError(f'{source}: [senders] {sid} must look like {{ party = "...", role = "..." }}')
        unknown = set(entry) - {"party", "role"}
        if unknown:
            raise ConfigError(f"{source}: [senders] {sid} has unknown key(s) {sorted(unknown)}; only party and role")
        party = entry.get("party")
        if party is not None and party not in parties:
            raise ConfigError(f"{source}: [senders] {sid} party {party!r} is not listed under [parties]")
        senders[sid] = SenderTag(party=party, role=entry.get("role"))

    return ProjectConfig(
        project_code=data.get("project_code"),
        project_name=data.get("project_name"),
        timezone=data.get("timezone", "Asia/Phnom_Penh"),
        parties=parties,
        senders=senders,
    )


def load_config(path: str | Path | None) -> ProjectConfig:
    """Read a project TOML file. None or a missing default file gives an empty config."""
    if path is None:
        return ProjectConfig()
    path = Path(path)
    return parse_config(tomllib.loads(path.read_text(encoding="utf-8")), source=str(path))
