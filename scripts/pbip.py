"""Tiny Power BI Project (PBIP) writer: TMDL semantic model + PBIR report.

Describe tables, measures, relationships and pages in Python; this module writes a
folder that Power BI Desktop opens directly (File > Open > <name>.pbip).
"""

from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
BASE_THEME = "CY24SU10"
THEME_DIR = Path(
    r"C:\Program Files\WindowsApps\Microsoft.MicrosoftPowerBIDesktop_2.159.1231.0_x64__8wekyb3d8bbwe"
    r"\bin\WebView2Resources\minerva\sharedresources\BaseThemes"
)

M_TYPES = {"int64": "Int64.Type", "double": "type number", "string": "type text", "dateTime": "type date", "boolean": "type logical"}


def gid() -> str:
    return str(uuid.uuid4())


def q(name: str) -> str:
    """Quote a TMDL object name when needed."""
    return f"'{name}'" if any(c in name for c in " .-()%₦'/") else name


@dataclass
class Column:
    name: str
    dtype: str  # int64 | double | string | dateTime | boolean
    fmt: str | None = None
    summarize: str = "none"
    sort_by: str | None = None
    is_key: bool = False
    hidden: bool = False


@dataclass
class Measure:
    name: str
    dax: str
    fmt: str | None = None
    folder: str | None = None


@dataclass
class Table:
    name: str
    csv: str
    columns: list[Column]
    measures: list[Measure] = field(default_factory=list)
    is_date: bool = False


def _tmdl_table(t: Table) -> str:
    lines = [f"table {q(t.name)}", f"\tlineageTag: {gid()}"]
    if t.is_date:
        lines.append("\tdataCategory: Time")
    lines.append("")
    for m in t.measures:
        dax = m.dax.strip()
        if "\n" in dax:
            body = "\n".join("\t\t\t" + ln for ln in dax.splitlines())
            lines.append(f"\tmeasure {q(m.name)} =\n{body}")
        else:
            lines.append(f"\tmeasure {q(m.name)} = {dax}")
        if m.fmt:
            lines.append(f"\t\tformatString: {m.fmt}")
        if m.folder:
            lines.append(f"\t\tdisplayFolder: {m.folder}")
        lines.append(f"\t\tlineageTag: {gid()}")
        lines.append("")
    for c in t.columns:
        lines.append(f"\tcolumn {q(c.name)}")
        lines.append(f"\t\tdataType: {c.dtype}")
        if c.is_key:
            lines.append("\t\tisKey")
        if c.hidden:
            lines.append("\t\tisHidden")
        if c.fmt:
            lines.append(f"\t\tformatString: {c.fmt}")
        lines.append(f"\t\tlineageTag: {gid()}")
        lines.append(f"\t\tsummarizeBy: {c.summarize}")
        lines.append(f"\t\tsourceColumn: {c.name}")
        if c.sort_by:
            lines.append(f"\t\tsortByColumn: {q(c.sort_by)}")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = Automatic")
        lines.append("")
    types = ", ".join(f'{{"{c.name}", {M_TYPES[c.dtype]}}}' for c in t.columns)
    m = [
        "let",
        f'    Source = Csv.Document(File.Contents(DataFolder & "{t.csv}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'    Kept = Table.SelectColumns(Promoted, {{{", ".join(chr(34) + c.name + chr(34) for c in t.columns)}}}),',
        f'    Typed = Table.TransformColumnTypes(Kept, {{{types}}}, "en-US")',
        "in",
        "    Typed",
    ]
    lines.append(f"\tpartition {q(t.name)} = m")
    lines.append("\t\tmode: import")
    lines.append("\t\tsource =")
    lines += ["\t\t\t\t" + ln for ln in m]
    lines.append("")
    lines.append("\tannotation PBI_ResultType = Table")
    lines.append("")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- report helpers

def col(entity: str, prop: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def meas(entity: str, prop: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(f: dict, display: str | None = None) -> dict:
    kind = "Column" if "Column" in f else "Measure"
    ent = f[kind]["Expression"]["SourceRef"]["Entity"]
    prop = f[kind]["Property"]
    p = {"field": f, "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}
    if display:
        p["displayName"] = display
    return p


def lit(v) -> dict:
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(hex_: str) -> dict:
    return {"solid": {"color": lit(hex_)}}


@dataclass
class Visual:
    vtype: str
    x: int
    y: int
    w: int
    h: int
    roles: dict = field(default_factory=dict)  # role -> list of (field, displayName|None)
    title: str | None = None
    sort: tuple | None = None  # (field, "Descending"|"Ascending")
    objects: dict = field(default_factory=dict)
    text: list | None = None  # for textbox: list of (text, size, bold, color)

    def to_json(self, name: str, z: int) -> dict:
        v: dict = {"visualType": self.vtype}
        if self.text is not None:
            paras = [
                {"textRuns": [{"value": t, "textStyle": {"fontSize": f"{s}pt", "fontWeight": "bold" if b else "normal", "color": c}}]}
                for (t, s, b, c) in self.text
            ]
            v["objects"] = {"general": [{"properties": {"paragraphs": paras}}]}
            v["drillFilterOtherVisuals"] = True
        else:
            qs = {r: {"projections": [proj(f, d) for (f, d) in items]} for r, items in self.roles.items()}
            v["query"] = {"queryState": qs}
            if self.sort:
                v["query"]["sortDefinition"] = {"sort": [{"field": self.sort[0], "direction": self.sort[1]}], "isDefaultSort": True}
            if self.objects:
                v["objects"] = self.objects
            v["drillFilterOtherVisuals"] = True
        vco: dict = {}
        if self.title:
            vco["title"] = [{"properties": {"show": lit(True), "text": lit(self.title)}}]
        elif self.vtype not in ("textbox",):
            vco["title"] = [{"properties": {"show": lit(False)}}]
        vco["border"] = [{"properties": {"show": lit(self.vtype != "textbox"), "color": color("#E4E7EC"), "radius": lit(8)}}]
        vco["dropShadow"] = [{"properties": {"show": lit(False)}}]
        v["visualContainerObjects"] = vco
        return {
            "$schema": f"{SCHEMA}/visualContainer/1.0.0/schema.json",
            "name": name,
            "position": {"x": self.x, "y": self.y, "z": z, "width": self.w, "height": self.h, "tabOrder": z},
            "visual": v,
        }


@dataclass
class Page:
    name: str
    display: str
    visuals: list[Visual]


def write_project(out_dir: Path, name: str, data_folder: Path, tables: list[Table], relationships: list[tuple],
                  pages: list[Page], theme: dict) -> Path:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    sm = out_dir / f"{name}.SemanticModel"
    rp = out_dir / f"{name}.Report"
    (sm / "definition" / "tables").mkdir(parents=True)
    (rp / "definition" / "pages").mkdir(parents=True)

    # ---- .pbip
    (out_dir / f"{name}.pbip").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{name}.Report"}}],
        "settings": {"enableAutoRecovery": True},
    }, indent=2), encoding="utf-8")
    (out_dir / ".gitignore").write_text("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n", encoding="utf-8")

    # ---- semantic model
    (sm / "definition.pbism").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}}, indent=2), encoding="utf-8")
    (sm / "definition" / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1600\n\n", encoding="utf-8")
    model = ["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
             "\tdiscourageImplicitMeasures", "\tsourceQueryCulture: en-US", "\tdataAccessOptions",
             "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
             f"	annotation PBI_QueryOrder = {json.dumps(['DataFolder'] + [t.name for t in tables])}", "",
             "	annotation __PBI_TimeIntelligenceEnabled = 0", ""]
    model += [f"ref table {q(t.name)}" for t in tables]
    (sm / "definition" / "model.tmdl").write_text("\n".join(model) + "\n", encoding="utf-8")
    folder = str(data_folder).rstrip("\\") + "\\"
    (sm / "definition" / "expressions.tmdl").write_text(
        f'expression DataFolder = "{folder}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"\tlineageTag: {gid()}\n\n\tannotation PBI_ResultType = Text\n\n", encoding="utf-8")
    for t in tables:
        (sm / "definition" / "tables" / f"{t.name}.tmdl").write_text(_tmdl_table(t), encoding="utf-8")
    rel = []
    for (ft, fc, tt, tc) in relationships:
        rel += [f"relationship {gid()}", f"\tfromColumn: {q(ft)}.{q(fc)}", f"\ttoColumn: {q(tt)}.{q(tc)}", ""]
    (sm / "definition" / "relationships.tmdl").write_text("\n".join(rel), encoding="utf-8")

    # ---- report
    (rp / "definition.pbir").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/1.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{name}.SemanticModel"}}}, indent=2), encoding="utf-8")
    d = rp / "definition"
    (d / "version.json").write_text(json.dumps({"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}, indent=2), encoding="utf-8")
    theme_file = f"{name}Theme.json"
    (d / "report.json").write_text(json.dumps({
        "$schema": f"{SCHEMA}/report/1.0.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": BASE_THEME, "reportVersionAtImport": "5.59", "type": "SharedResources"},
            "customTheme": {"name": theme_file, "reportVersionAtImport": "5.59", "type": "RegisteredResources"},
        },
        "layoutOptimization": "None",
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": BASE_THEME, "path": f"BaseThemes/{BASE_THEME}.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": theme_file, "path": theme_file, "type": "CustomTheme"}]},
        ],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True},
    }, indent=2), encoding="utf-8")
    shared = rp / "StaticResources" / "SharedResources" / "BaseThemes"
    shared.mkdir(parents=True)
    shutil.copy(THEME_DIR / f"{BASE_THEME}.json", shared / f"{BASE_THEME}.json")
    reg = rp / "StaticResources" / "RegisteredResources"
    reg.mkdir(parents=True)
    (reg / theme_file).write_text(json.dumps(theme, indent=2), encoding="utf-8")

    page_names = []
    for i, p in enumerate(pages, 1):
        pname = f"page{i:02d}_{p.name}"
        page_names.append(pname)
        pd_ = d / "pages" / pname
        (pd_ / "visuals").mkdir(parents=True)
        (pd_ / "page.json").write_text(json.dumps({
            "$schema": f"{SCHEMA}/page/1.0.0/schema.json",
            "name": pname, "displayName": p.display, "displayOption": "FitToPage", "height": 720, "width": 1280,
        }, indent=2), encoding="utf-8")
        for z, v in enumerate(p.visuals):
            vname = f"{pname}_v{z:02d}"
            (pd_ / "visuals" / vname).mkdir()
            (pd_ / "visuals" / vname / "visual.json").write_text(json.dumps(v.to_json(vname, z * 1000), indent=2, ensure_ascii=False), encoding="utf-8")
    (d / "pages" / "pages.json").write_text(json.dumps({
        "$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json", "pageOrder": page_names, "activePageName": page_names[0],
    }, indent=2), encoding="utf-8")
    return out_dir / f"{name}.pbip"
