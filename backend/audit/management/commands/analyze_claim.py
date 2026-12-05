import json
from pathlib import Path

from django.core.management.base import BaseCommand

from audit import engine, services
from audit.models import AuditEvent, Claim


class Command(BaseCommand):
    help = "Read every .txt/.pdf in a folder, let the AI extract facts, and print the decision + audit trail"

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--claim-id", default="CLM-1042")
        parser.add_argument("--extraction-json", help="skip the AI and use a saved extraction (for offline testing)")

    def handle(self, *a, **o):
        folder = Path(o["folder"])
        claim, _ = Claim.objects.get_or_create(claim_id=o["claim_id"])
        claim.documents.all().delete()
        for p in sorted(folder.iterdir()):
            if p.suffix.lower() in (".txt", ".pdf"):
                claim.documents.create(name=p.name, text=services.read_file(p))
        self.stdout.write(f"Loaded {claim.documents.count()} documents\n")

        extraction = json.loads(Path(o["extraction_json"]).read_text()) if o["extraction_json"] else None
        d = services.analyze(claim, extraction)
        self.stdout.write(engine.explain(d.trace))
        self.stdout.write("\n\nAudit chain: " + str(services.verify_chain()))

        e = AuditEvent.objects.last()
        original = e.payload["decision"]
        e.payload["decision"] = "DENY" if original == "APPROVE" else "APPROVE"
        e.save()
        self.stdout.write("After tampering: " + str(services.verify_chain()))
        e.payload["decision"] = original
        e.save()