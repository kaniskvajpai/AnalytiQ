"""Point the shipped PBIP template at the locally generated CSV, before opening it."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "powerbi_retail/AnalytIQ.SemanticModel/model.bim"
CSV = ROOT / "artifacts/current/retail_for_powerbi.csv"

def main():
    if not CSV.is_file():
        raise SystemExit("Run the full retail pipeline before configuring Power BI.")
    if not MODEL.is_file():
        raise SystemExit("Saved TMDL model detected; set DataFilePath in Power BI Desktop instead.")
    doc = json.loads(MODEL.read_text(encoding="utf-8-sig"))
    for expression in doc["model"]["expressions"]:
        if expression["name"] == "DataFilePath":
            # M string paths escape double quotes, not backslashes.
            value = str(CSV.resolve()).replace('"', '""')
            expression["expression"] = f'"{value}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=false]'
            break
    else:
        raise SystemExit("DataFilePath parameter missing.")
    MODEL.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Configured the local PBIP CSV path. Keep machine-specific changes private.")

if __name__ == "__main__":
    main()
