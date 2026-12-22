"""Offline invariants for the published cohort. Run from the repository root."""
import json
import math
import re
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from statistics import mean, median, stdev

from benchmarks.llm.publication import DATA, ROOT, ORDER, read


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requests = read("requests")
        cls.windows = {r["block"]: r for r in read("windows")}

    def test_inventory(self):
        counts = read("counts")
        for row in counts:
            self.assertEqual(row["attempted"], row["completed"])
            self.assertEqual(row["completed"], row["first"] + row["warmup"] + row["measured"])
        self.assertEqual([sum(r[k] for r in counts) for k in
                          ("attempted","first","warmup","measured","complete_windows")], [624,44,66,514,16])
        self.assertEqual(sum(r["requests"] for r in read("local")),230)
        self.assertEqual(sum(r["waves"] for r in read("local")),190)
        self.assertEqual(len(self.requests),284)
        self.assertEqual(Counter(r["block"] for r in self.requests), {k:v["n"] for k,v in self.windows.items()})

    def test_boundaries(self):
        for r in self.requests:
            self.assertGreaterEqual(min(r[k] for k in ("client_gap_ms","gateway_gap_ms","backend_gap_ms")),0)
            self.assertAlmostEqual(r["client_ms"] - r["gateway_ms"],r["client_gap_ms"])
            self.assertAlmostEqual(r["gateway_ms"] - r["backend_ms"],r["gateway_gap_ms"])
            self.assertAlmostEqual(r["client_ms"],r["remaining_ms"] + r["prefill_ms"] + r["decode_ms"])
            self.assertAlmostEqual(r["remaining_ms"],r["client_gap_ms"]+r["gateway_gap_ms"]+r["backend_gap_ms"])
            self.assertAlmostEqual(r["decode_tps"]*r["decode_ms"]/1000,r["output_tokens"]-1)
            self.assertAlmostEqual(r["prefill_tps"]*r["prefill_ms"]/1000,r["input_tokens"])
            self.assertAlmostEqual(r["ms_per_step"],1000/r["decode_tps"])
            self.assertLessEqual(r["ttft_ms"],r["backend_ms"])

    def test_summaries(self):
        keys = list(self.requests[0])[list(self.requests[0]).index("client_ms"):]
        for row in [*read("fixed"),*(self.windows[k] for k in ORDER)]:
            rows=[r for r in self.requests if r["block"]==row["block"]
                  and ("case" not in row or r["case"]==row["case"])]
            self.assertEqual(len(rows),row["n"])
            for k in keys:
                self.assertAlmostEqual(row[k],median(r[k] for r in rows))
                if "mean_"+k in row:
                    self.assertAlmostEqual(row["mean_"+k],mean(r[k] for r in rows))
            self.assertAlmostEqual(row["mean_client_ms"],sum(row["mean_"+k+"_ms"]
                                   for k in ("prefill","decode","remaining")))
            values=sorted(r["client_ms"] for r in rows)
            self.assertEqual(row["p95_ms"],values[math.ceil(.95*len(rows))-1])
            self.assertAlmostEqual(row["sd_ms"],stdev(values))
            if "case" in row:
                self.assertEqual({(q["input_tokens"],q["output_tokens"]) for q in rows},
                                 {(row["input_tokens"],row["output_tokens"])})

    def test_scope_and_cpu(self):
        self.assertEqual(sum(r["samples"] for r in self.windows.values()),17189)
        for k,r in self.windows.items():
            self.assertEqual(r["coverage"],"complete")
            self.assertGreaterEqual(min(r["pre_s"],r["post_s"]),5)
            self.assertLessEqual(r["max_gap_s"],.52)
            self.assertEqual((r["oom"],r["oom_kill"],r["nr_throttled"]),(0,0,0))
            self.assertEqual(r["route"],"gateway" if k.startswith("gw") else "dashboard")
            self.assertEqual((r["threads"],r["context"],r["slots"]),
                             (2,2048,1) if r["stage"] in ("industrial","relaxed") else (1,1024,1))
            tokens=sum(x["output_tokens"] for x in self.requests if x["block"]==k)
            self.assertAlmostEqual(r["cpu_s"]*r["n"]*1000/tokens,r["cpu_ms_token"])
        for k in ("edge05","edge3b"):
            trace=[r for r in read("trace") if r["block"]==k]
            self.assertEqual(len(trace),self.windows[k]["samples"]-1)
            self.assertEqual({r["phase"] for r in trace},{"idle","warmup","steady","other"})
            steady=[r for r in trace if r["phase"]=="steady"]
            active=sum(r["duration_s"]*r["cpu_pct"] for r in steady)/sum(r["duration_s"] for r in steady)
            self.assertAlmostEqual(active,self.windows[k]["active_pct"],places=4)

    def test_matched_quality(self):
        outcomes=read("quality")
        self.assertEqual(len(outcomes),144)
        expected=[(8,0,1,8),(12,1,2,6),(12,4,1,4),(7,4,1,4),(15,2,1,6),(10,4,1,4)]
        labels=None
        for k,tally in zip(ORDER,expected):
            cases={r["case"]:r for r in outcomes if r["block"]==k}
            self.assertEqual(len(cases),24)
            labels=labels or set(cases)
            self.assertEqual(set(cases),labels)
            counts=Counter(r["outcome"] for r in cases.values())
            self.assertEqual(tuple(counts[g] for g in ("Hit","Pass","Review","Fail")),tally)
            for row in (r for r in self.requests if r["block"]==k):
                case=cases[row["case"]]
                self.assertEqual(case["stop"],row["stop"])
                strict=int(row["case"][:2])<=15
                self.assertIn(case["outcome"],("Hit","Miss") if strict else ("Pass","Review","Fail"))
                self.assertEqual(row["cap"],((32 if strict else 96) if k.startswith("original")
                                             else (64 if strict else 256)))
        for model in ("3b","7b"):
            def inputs(stage):
                return {r["case"]:r["input_tokens"] for r in self.requests if r["block"]==stage+model}
            a,b=inputs("relaxed"),inputs("industrial")
            self.assertEqual({b[x]-a[x] for x in labels},{207})

    def test_predictor(self):
        v=json.loads((DATA/"predictor.json").read_text())
        self.assertEqual(v["test_rows_inferred"],math.ceil(.3*v["rows"]))
        self.assertEqual((v["mae_h"],v["r2"],v["parity_rows"]),(10.9566,.983,10000))
        self.assertLess(v["mean_abs_h"],v["max_abs_h"])
        self.assertLess(v["max_abs_h"],.01)
        self.assertEqual(v["above_0_01_h"],0)

    def test_complete_exports(self):
        from PIL import Image
        index=(ROOT/"asset-index.md").read_text()
        for link in re.findall(r"\]\(([^)]+)\)",index):
            self.assertTrue((ROOT/link).is_file(),link)
        assets=list(ROOT.glob("*/*/*.pdf"))
        self.assertEqual(len(assets),32)
        for path in assets:
            key=path.stem.removesuffix("-transparent")
            self.assertIn(key,index)
            if key.startswith("t"):
                self.assertTrue(read(key+("-poster" if path.parent.name=="poster" else "")))
            self.assertIn(b"/FontFile2",path.read_bytes())
            svg=ET.parse(path.with_suffix(".svg")).getroot()
            for elem in svg.iter():
                self.assertTrue(elem.get("{http://www.w3.org/1999/xlink}href","#").startswith("#"))
            with Image.open(path.with_suffix(".png")) as image:
                image.load()
                self.assertAlmostEqual(image.info["dpi"][0],600,places=1)
                self.assertEqual(image.getpixel((0,0))[3],0 if path.stem.endswith("transparent") else 255)
                for pixels,attr in zip(image.size,("width","height")):
                    self.assertLessEqual(abs(pixels-float(svg.get(attr)[:-2])*600/72),1.1)
        with Image.open(ROOT/"contact-sheet.png") as sheet:
            sheet.verify()
