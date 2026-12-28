import base64,gzip,json,re,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"powerbi"

class PowerBIDefinitionTests(unittest.TestCase):
    def test_bindings_and_embedded_data(self):
        model=json.loads((BASE/"AnalytIQ.SemanticModel"/"model.bim").read_text())["model"]
        tables={t["name"]:t for t in model["tables"]}
        fact=tables["FactOrders"]
        self.assertEqual(len(fact["measures"]),13)
        source="\n".join(fact["partitions"][0]["source"]["expression"])
        b64=re.search(r'Text.Combine\(\{(.*?)\}\)',source).group(1)
        encrypted="".join(re.findall(r'"([A-Za-z0-9+/=]+)"',b64))
        self.assertEqual(gzip.decompress(base64.b64decode(encrypted)),(ROOT/"sample_data"/"orders_for_powerbi.csv").read_bytes())
        modelpath=(BASE/"AnalytIQ.Report"/"definition.pbir")
        binding=json.loads(modelpath.read_text())["datasetReference"]["byPath"]["path"]
        self.assertEqual((modelpath.parent/binding).resolve(),(BASE/"AnalytIQ.SemanticModel").resolve())
        page_root=BASE/"AnalytIQ.Report"/"definition"/"pages"
        pages=json.loads((page_root/"pages.json").read_text())["pageOrder"]
        self.assertEqual(len(pages),3)
        count=0
        for page in pages:
            metadata=json.loads((page_root/page/"page.json").read_text())
            for path in (page_root/page/"visuals").glob("*/visual.json"):
                count+=1
                visual=json.loads(path.read_text())
                pos=visual["position"]
                self.assertLessEqual(pos["x"]+pos["width"],metadata["width"])
                self.assertLessEqual(pos["y"]+pos["height"],metadata["height"])
                for role in visual["visual"]["query"]["queryState"].values():
                    for projection in role["projections"]:
                        kind,value=next(iter(projection["field"].items()))
                        table=value["Expression"]["SourceRef"]["Entity"]
                        property=value["Property"]
                        self.assertIn(property,{item["name"] for item in tables[table]["columns" if kind=="Column" else "measures"]})
        self.assertEqual(count,21)

if __name__=="__main__":unittest.main()
