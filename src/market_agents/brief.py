"""The brief: what is being launched, where, for whom and against whom."""
from pathlib import Path

from pydantic import BaseModel, field_validator


def bare_site(text):
    """https://www.Zendesk.com/pricing becomes zendesk.com."""
    site = text.strip().lower().split("://")[-1].split("/")[0]
    return site.removeprefix("www.")


class Competitor(BaseModel):
    name: str
    site: str = ""      # its own pages count as an official source for what it sells and charges

    _tidy = field_validator("site")(bare_site)


class Brief(BaseModel):
    product: str
    market: str
    region: str
    buyers: str
    goal: str = "A launch plan for the first 90 days, built on evidence"
    competitors: list[Competitor]
    public_bodies: list[str] = []      # regulators and public offices of this market, such as rbi.org.in

    @field_validator("public_bodies")
    @classmethod
    def _tidy_bodies(cls, sites):
        return [bare_site(s) for s in sites if s.strip()]

    @classmethod
    def load(cls, path):
        return cls.model_validate_json(Path(path).read_text(encoding="utf-8"))

    @property
    def official_sites(self):
        return [c.site for c in self.competitors if c.site] + self.public_bodies

    def as_text(self):
        """The brief the way the agents read it."""
        rivals = ", ".join(f"{c.name} ({c.site})" if c.site else c.name for c in self.competitors)
        lines = {"Product": self.product, "Market": self.market, "Region": self.region, "Buyers": self.buyers,
                 "Goal": self.goal, "Competitors": rivals}
        return "\n".join(f"{name}: {value}" for name, value in lines.items())


def competitors_from(text):
    """Reads "Zendesk zendesk.com, Intercom intercom.com". The site is optional."""
    found = []
    for part in text.split(","):
        words = part.replace("(", " ").replace(")", " ").split()
        sites = [w for w in words if "." in w.strip(".")]
        name = " ".join(w for w in words if w not in sites)
        if words:
            found.append(Competitor(name=name or sites[0], site=sites[0] if sites else ""))
    return found
