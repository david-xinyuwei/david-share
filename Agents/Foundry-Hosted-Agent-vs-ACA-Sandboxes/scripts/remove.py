"""Delete everything setup.py created: the whole resource group, then the soft-deleted Foundry account.

python scripts/remove.py          lists what would be deleted and stops
python scripts/remove.py --yes    deletes it
"""
import argparse

from common import SETTINGS, az, settings

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--yes", action="store_true")
a = p.parse_args()
cfg = settings()
rg, scope = cfg["resourceGroup"], ("--subscription", cfg["subscription"])
for r in az("resource", "list", "-g", rg, *scope):
    print(f"  {r['type']:<55} {r['name']}")
if not a.yes:
    raise SystemExit(f"Nothing was deleted. python scripts/remove.py --yes deletes the resource group {rg} with everything listed above.")
az("group", "delete", "-n", rg, "--yes", *scope)
az("cognitiveservices", "account", "purge", "-n", cfg["account"], "-g", rg, "-l", cfg["location"], *scope, check=False)
SETTINGS.unlink()
print(f"deleted; resource group exists: {az('group', 'exists', '-n', rg, *scope)}")
