"""Rule-based risk library used by the offline agents.

This is the deterministic fallback when no LLM is configured or an LLM call
fails. It is intentionally simple: a curated list of common failure causes per
plan template, lightly personalised from the plan's own fields. It is NOT a
substitute for the LLM agents and runs are labelled "offline" in the UI.
"""

# Each item: title, category, likelihood, impact, agent, reason, mitigations, signal, triggers(index)
GENERIC = [
    dict(
        title="Schedule slips past the target date", category="Schedule", l=4, i=3, agent="skeptic",
        reason="Plans are usually written assuming nothing slips (planning fallacy).",
        mitigations=["Add a 20% schedule buffer and re-baseline the timeline", "Define a minimum viable launch scope that can ship on time"],
        signal="Any milestone is more than one week behind plan",
    ),
    dict(
        title="Costs exceed the available budget", category="Budget", l=4, i=4, agent="skeptic",
        reason="Early estimates omit fees, rework and small recurring costs.",
        mitigations=["Build a line-item budget with a 15% contingency", "Review actual spend against budget every week"],
        signal="Spend reaches 50% of budget before 40% of the work is done",
        triggers="Schedule",
    ),
    dict(
        title="A key person becomes unavailable", category="People", l=3, i=5, agent="skeptic",
        reason="Single points of failure in the team make the plan fragile.",
        mitigations=["Document each critical role and name a backup", "Cross-train one teammate on the highest-risk role"],
        signal="A key person misses two consecutive check-ins",
    ),
    dict(
        title="Demand or participation is lower than assumed", category="Market", l=3, i=3, agent="skeptic",
        reason="Interest is usually overestimated before real customers or attendees are asked.",
        mitigations=["Run a small demand test (pre-signups, survey) before committing spend", "Set a go/no-go threshold for demand"],
        signal="Pre-signups are under 50% of target one month out",
    ),
]

BY_TEMPLATE = {
    "event": [
        dict(
            title="Required permit or venue approval arrives late", category="Legal", l=4, i=5, agent="specialist",
            reason="Approvals depend on third parties with their own timelines.",
            mitigations=["Submit the permit application now and confirm the processing time in writing", "Identify a backup venue that needs no special approval"],
            signal="Permit not marked approved 3 weeks before the event", triggers="Budget",
        ),
        dict(
            title="Vendor cancels or fails to deliver", category="Vendors", l=3, i=4, agent="specialist",
            reason="Small vendors cancel last minute more often than planned for.",
            mitigations=["Sign written agreements with cancellation terms", "Line up a second vendor for each critical service"],
            signal="A vendor has not confirmed 2 weeks before the event",
        ),
        dict(
            title="Weather disrupts outdoor activities", category="Weather", l=3, i=3, agent="specialist",
            reason="Outdoor events carry weather exposure that a date cannot remove.",
            mitigations=["Prepare an indoor or covered fallback plan", "Set a weather decision deadline and communicate it"],
            signal="Forecast shows >40% chance of rain 3 days out",
        ),
        dict(
            title="Not enough volunteers or staff on the day", category="People", l=3, i=3, agent="specialist",
            reason="Volunteer turnout is typically below sign-ups.",
            mitigations=["Recruit 30% more volunteers than needed", "Send shift reminders 48 hours and 2 hours before"],
            signal="Under 80% of shifts filled one week out",
        ),
    ],
    "business": [
        dict(
            title="Licenses or permits are delayed", category="Legal", l=4, i=5, agent="specialist",
            reason="Operating licences depend on external agencies.",
            mitigations=["File all licence applications immediately and track status weekly", "Confirm requirements with the local authority in writing"],
            signal="Any licence still pending 4 weeks before opening", triggers="Budget",
        ),
        dict(
            title="Cash runs out before revenue stabilises", category="Cash flow", l=3, i=5, agent="specialist",
            reason="Revenue ramps slower than fixed costs begin.",
            mitigations=["Model 6 months of cash flow with a low-sales scenario", "Arrange a small line of credit or reserve before launch"],
            signal="Cash on hand covers fewer than 8 weeks of fixed costs",
        ),
        dict(
            title="Equipment fails or supplier is unreliable", category="Operations", l=2, i=4, agent="specialist",
            reason="Critical equipment and single suppliers are single points of failure.",
            mitigations=["Get a second supplier quote for key inputs", "Schedule preventive maintenance and keep spares of cheap critical parts"],
            signal="Supplier misses a delivery date",
        ),
    ],
    "software": [
        dict(
            title="Scope creep delays the release", category="Scope", l=4, i=4, agent="specialist",
            reason="Feature requests accumulate without a freeze point.",
            mitigations=["Write a scope statement and freeze it two weeks before release", "Keep a 'later' backlog and review it only after launch"],
            signal="More than 3 unplanned features added in a sprint", triggers="Schedule",
        ),
        dict(
            title="A critical dependency or API changes or breaks", category="Technical", l=3, i=4, agent="specialist",
            reason="Third-party APIs and libraries change without notice.",
            mitigations=["Pin dependency versions and wrap external APIs behind one module", "Add a smoke test that calls each external API"],
            signal="Smoke test against an external API fails",
        ),
        dict(
            title="Insufficient testing lets serious bugs reach users", category="Quality", l=3, i=4, agent="specialist",
            reason="Testing is the first thing cut when the schedule is tight.",
            mitigations=["Write tests for the core user workflow first", "Reserve the final week for bug fixing only"],
            signal="Core workflow has no automated test two weeks before release",
        ),
        dict(
            title="Deployment fails or differs from the dev environment", category="Operations", l=3, i=3, agent="specialist",
            reason="Environment differences surface only at deployment time.",
            mitigations=["Do a trial deployment early and document the steps", "Keep configuration in environment variables, not code"],
            signal="No successful trial deployment one month before the deadline",
        ),
    ],
    "custom": [
        dict(
            title="Key assumptions in the plan turn out to be wrong", category="Assumptions", l=3, i=4, agent="specialist",
            reason="Untested assumptions are the most common hidden cause of failure.",
            mitigations=["List the five assumptions the plan depends on and test the riskiest one first"],
            signal="An assumption is contradicted by new evidence",
        ),
        dict(
            title="An external dependency is not delivered on time", category="Dependencies", l=3, i=4, agent="specialist",
            reason="Work that depends on others is outside the team's direct control.",
            mitigations=["Agree dates with every dependency owner and check in weekly"],
            signal="A dependency owner has not confirmed their date",
        ),
    ],
}

INTERVIEWER_QUESTIONS = {
    "event": [
        "Do you have the permits or venue approvals you need, and when will you know?",
        "Who are the vendors or partners you depend on?",
        "How many attendees do you need for the event to count as a success?",
    ],
    "business": [
        "Which licences or permits do you need, and what is their status?",
        "How many months of costs can you cover with no revenue?",
        "Who are your key suppliers, and do you have a backup?",
    ],
    "software": [
        "Which external APIs, libraries or services does the project depend on?",
        "What is the single feature that must work for the project to count as done?",
        "Who will test it, and when?",
    ],
    "custom": [
        "What are the biggest assumptions this plan depends on?",
        "Which people or organisations outside your control does it depend on?",
        "What would make you call this plan a failure?",
    ],
}


def items_for(template: str, agent: str):
    pool = GENERIC if agent == "skeptic" else BY_TEMPLATE.get(template, BY_TEMPLATE["custom"])
    return [dict(x) for x in pool if x["agent"] == agent]
