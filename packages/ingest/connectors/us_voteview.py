import csv
import io
from collections.abc import Iterator
from datetime import date, datetime

import httpx

from packages.core.schemas.canonical import CanonicalVoteCast, CanonicalVoteEvent
from packages.ingest.connectors.base import RawRecord

DATA_BASE = "https://voteview.com/static/data/out"
CURRENT_CONGRESS = 119

# ICPSR cast codes: 1-3 = Yea variants, 4-6 = Nay variants, 7/8 = Present, 9 = Not Voting.
# https://voteview.com/articles/data_help_votes
_CAST_CODE_MAP = {
    "1": "yes", "2": "yes", "3": "yes",
    "4": "no", "5": "no", "6": "no",
    "7": "abstain", "8": "abstain",
    "9": "absent",
}


def _fetch_csv(url: str) -> list[dict[str, str]]:
    response = httpx.get(url, timeout=60.0)
    response.raise_for_status()
    return list(csv.DictReader(io.StringIO(response.text)))


def _id(value: str) -> str:
    """Older Voteview files write IDs as floats ("14009.0") in one file and ints
    ("14009") in another, so join keys are normalized before matching."""
    return str(int(float(value)))


class USVoteviewConnector:
    source_key = "us_voteview"

    def __init__(self, congress: int = CURRENT_CONGRESS, chamber: str = "House") -> None:
        self.congress = congress
        self.chamber = chamber  # "House" or "Senate"

    def fetch(self, since: datetime | None = None) -> Iterator[RawRecord]:
        # Voteview publishes full-Congress CSV snapshots, not incremental deltas;
        # `since` is accepted for Connector-protocol compatibility but every fetch
        # re-reads the full current-Congress file (idempotent upsert handles the rest).
        chamber_code = "H" if self.chamber == "House" else "S"
        prefix = f"{chamber_code}{self.congress:03d}"  # Voteview zero-pads: H099, H001

        rollcalls = {
            _id(row["rollnumber"]): row
            for row in _fetch_csv(f"{DATA_BASE}/rollcalls/{prefix}_rollcalls.csv")
        }
        members = {_id(row["icpsr"]): row for row in self.fetch_members()}
        votes = _fetch_csv(f"{DATA_BASE}/votes/{prefix}_votes.csv")

        for vote in votes:
            member = members.get(_id(vote["icpsr"]))
            rollcall = rollcalls.get(_id(vote["rollnumber"]))
            if member is None or rollcall is None:
                continue  # a cast with no bioguide mapping
            yield RawRecord({"vote": vote, "member": member, "rollcall": rollcall})

    def fetch_members(self) -> list[dict[str, str]]:
        """Members with a bioguide ID, plus the President: Voteview records his
        announced positions on roll calls as votes and scores him like a member.
        """
        prefix = f"{'H' if self.chamber == 'House' else 'S'}{self.congress:03d}"
        return [
            row
            for row in _fetch_csv(f"{DATA_BASE}/members/{prefix}_members.csv")
            if row.get("bioguide_id") or row["chamber"] == "President"
        ]

    def normalize(
        self, raw: RawRecord
    ) -> list[CanonicalVoteEvent | CanonicalVoteCast]:
        vote = raw["vote"]
        member = raw["member"]
        rollcall = raw["rollcall"]

        chamber_code = "H" if self.chamber == "House" else "S"
        roll_number = _id(vote["rollnumber"])
        event_id = f"{chamber_code}{self.congress}-{roll_number}"

        event_date: date | None = None
        if rollcall.get("date"):
            event_date = date.fromisoformat(rollcall["date"])

        option = _CAST_CODE_MAP.get(_id(vote["cast_code"]), "absent")

        return [
            CanonicalVoteEvent(
                external_id=event_id,
                chamber=self.chamber,
                congress=self.congress,
                roll_number=int(roll_number),
                date=event_date,
                question=rollcall.get("vote_question") or None,
                description=rollcall.get("vote_desc") or rollcall.get("dtl_desc") or None,
                result=rollcall.get("vote_result") or None,
                bill_external_id=rollcall.get("bill_number") or None,
            ),
            CanonicalVoteCast(
                vote_event_external_id=event_id,
                person_bioguide_id=member["bioguide_id"] or None,
                president=member["chamber"] == "President",
                option=option,
            ),
        ]
