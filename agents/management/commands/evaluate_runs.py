"""
Run the fixed evaluation plans through the real pipeline and save what happened.

    python manage.py evaluate_runs [--offline] [--label before|after]

Writes docs/ai_eval/eval_<label>.csv and .md. Latency, risk counts, scores and which backend produced each step are
measured. The "quality" column is left blank on purpose: a person reads each run and rates it 1-10.
"""
import csv
import time
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from agents.ai.client import describe_backends
from agents.ai.pipeline import run_pipeline
from agents.eval_cases import CASES, build_plan

FIELDS = ["test", "template", "expected", "mode", "backend", "latency_s", "risks", "top_risks", "total_score",
          "mitigations", "fallback_steps", "error", "quality_1_10", "reviewer_notes"]


class Command(BaseCommand):
    help = "Evaluate the agent pipeline on 5 fixed plans and write docs/ai_eval/eval_<label>.csv/.md"

    def add_arguments(self, parser):
        parser.add_argument("--offline", action="store_true", help="Skip the models and evaluate the offline rules.")
        parser.add_argument("--label", default="latest")

    def handle(self, *args, **opts):
        user, _ = User.objects.get_or_create(username="eval-bot")
        rows = []
        for case in CASES:
            plan = build_plan(user, case)
            start = time.time()
            run = run_pipeline(plan, allow_llm=not opts["offline"])
            seconds = time.time() - start
            risks = list(run.risks.all().order_by("code"))
            top = "; ".join(f"{r.code} {r.title} ({r.score})" for r in sorted(risks, key=lambda r: -r.score)[:3])
            rows.append({
                "test": case["id"], "template": case["template"], "expected": case["expect"], "mode": run.mode,
                "backend": run.model_name, "latency_s": round(seconds, 2), "risks": run.risk_count, "top_risks": top,
                "total_score": run.total_score, "mitigations": sum(r.mitigations.count() for r in risks),
                "fallback_steps": run.messages.filter(kind="error").count(), "error": run.error,
                "quality_1_10": "", "reviewer_notes": "",
            })
            self.stdout.write(f"{case['id']}: {run.status} {run.mode} {seconds:.1f}s, {run.risk_count} risks")
            plan.delete()  # evaluation plans are throwaway
        out = Path(settings.BASE_DIR) / "docs" / "ai_eval"
        out.mkdir(parents=True, exist_ok=True)
        csv_path = out / f"eval_{opts['label']}.csv"
        with csv_path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        md = [f"# Agent pipeline evaluation ({opts['label']})", "",
              f"Backends configured: {', '.join(describe_backends()) or 'none (offline rules)'}. Quality is rated by a person; blank = not yet rated.", "",
              "| Test | Mode | Latency (s) | Risks | Fallback steps | Top 3 risks | Quality (1-10) |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            md.append(f"| {r['test']} | {r['mode']} | {r['latency_s']} | {r['risks']} | {r['fallback_steps']} | {r['top_risks']} | {r['quality_1_10'] or '_to rate_'} |")
        (out / f"eval_{opts['label']}.md").write_text("\n".join(md) + "\n")
        self.stdout.write(self.style.SUCCESS(f"Wrote {csv_path}"))
