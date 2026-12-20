import { useEffect, useState } from "react";
import { type FileTab, type Engines, type Plan, call, discard, download, post, upload } from "./api";
import { labels, FilePick } from "./widgets";
import { Download, FileCheck2, Check, ArrowRight, Settings2, FileOutput, ScanLine } from "lucide-react";

const enginesPromise = call<Engines>("engines", {});
interface Props {
  visible: boolean;
  busy: string;

  doc: FileTab;
  t: (en: string, zh: string) => string;
  zh: boolean;
  run: (label: string, action: () => Promise<void>) => Promise<void>;
  fail: (msg: string) => void;
}

export function Inspector({ visible, busy, doc, t, zh, run, fail }: Props) {
  const markdown = doc.ext === ".md",
    pdf = doc.ext === ".pdf",
    word = doc.ext === ".docx";
  const [engines, env] = useState<Engines>(),
    [mode, choose] = useState(""),
    [embed, attach] = useState(false),
    [toc, contents] = useState(false),
    [ocr, setOcr] = useState("eng");
  const [profile, setProfile] = useState<File>(),
    [baseline, setBaseline] = useState<File>(),
    [plan, proposal] = useState<Plan>();
  const [margin, mm] = useState(25),
    [binding, gutter] = useState(0),
    [anchor, detect] = useState("none");
  const routes = Object.entries(engines?.routes || {}).filter(
    ([m, r]) =>
      r.source === doc.ext && (["reflow", "word"].includes(m) ? engines?.platform === "win32" : true),
  );
  const route = routes.find(([m]) => m === mode) || routes.find(([m]) => m === "article") || routes[0];
  const outputPdf = route?.[1].target === ".pdf",
    typeset = ["latex", "article"].includes(route?.[0]);
  useEffect(() => {
    enginesPromise.then(env).catch((e) => fail(e.message));
  }, []);

  useEffect(() => {
    proposal(undefined);
    attach(false);
    contents(false);
  }, [doc.key, profile, margin, binding, anchor]);
  function perform(action: string, label: string) {
    void run(label + " · " + doc.name, async () => {
      const tmp: string[] = [];
      async function send(ext: string, blob: Blob) {
        const key = await upload(ext, blob);
        tmp.push(key);
        return key;
      }
      try {
        const key = doc.key || (await send(doc.ext, new Blob([doc.text || ""])));
        const config = {
          key,
          profile:
            action !== "convert" && profile
              ? await send(profile.name.toLowerCase().endsWith(".json") ? ".json" : ".yaml", profile)
              : undefined,
          baseline:
            baseline && ["audit", "publish"].includes(action) ? await send(".pdf", baseline) : undefined,
          rules: {
            name: doc.name,
            page_mm: { top: margin, left: margin, bottom: margin, right: margin, gutter: binding },
            anchor,
          },
          renderer: engines?.platform === "win32" ? "word" : "office",
          mode: route?.[0],
          embed: action === "convert" && outputPdf && embed,
          toc: typeset && toc,
          language: ocr,
          revision: plan?.revision,
          profile_revision: plan?.profile_revision,
        };
        if (action === "plan") {
          proposal(await call<Plan>(action, config));
          return;
        }
        const ext =
          action === "audit"
            ? ".review.html"
            : action === "publish"
              ? ".release.zip"
              : action === "apply"
                ? ".formatted.docx"
                : route[1].target;
        const response = await post(action, JSON.stringify(config));
        const file = await response.blob();
        const status = response.headers.get("X-Review-Status");
        if (status && status !== "pass")
          fail(
            t(
              "Review required. Open the report for the pending checks.",
              "文件已生成。请打开复核报告查看未通过的项目。",
            ),
          );
        download(file, doc.name.slice(0, -doc.ext.length) + ext);
      } finally {
        tmp.forEach(discard);
      }
    });
  }
  if (!visible) return null;
  return (
    <aside className="settings">
      <h4>
        <FileOutput />
        {t("Export", "导出文稿")}
      </h4>
      <select aria-label="Format" value={route?.[0] || ""} onChange={(e) => choose(e.target.value)}>
        {routes.map(([key, r]) => (
          <option value={key} key={key}>
            {r.target.slice(1).toUpperCase()} · {labels[key]?.[+zh] || key}
          </option>
        ))}
      </select>
      {typeset && (
        <label className="check">
          <input type="checkbox" checked={toc} onChange={(e) => contents(e.target.checked)} />
          {t("Table of contents", "生成目录")}
        </label>
      )}
      {route?.[0] === "ocr" && (
        <input aria-label="OCR languages" value={ocr} onChange={(e) => setOcr(e.target.value)} />
      )}
      {outputPdf && (
        <label className="check">
          <input type="checkbox" checked={embed} onChange={(e) => attach(e.target.checked)} />
          {t("Attach entire source", "内嵌完整原稿")}
        </label>
      )}
      {embed && outputPdf && (
        <p className="warn">
          {t(
            "Anyone with this PDF can extract the full source, including revisions.",
            "PDF 收件人可以提取原稿，包括修订记录。",
          )}
        </p>
      )}
      <button
        className="primary"
        disabled={!route || !!busy}
        onClick={() => perform("convert", route[1].target)}
      >
        <Download />
        {t("Export", "导出")} {route?.[1].target.slice(1).toUpperCase()}
        <ArrowRight />
      </button>
      {(pdf || word || markdown) && (
        <>
          <h4>
            <Settings2 />
            {t("Print profile", "排版规范")}
          </h4>
          <FilePick
            title={t("Load YAML or JSON", "导入 YAML 或 JSON")}
            accept=".yaml,.yml,.json"
            file={profile}
            set={setProfile}
          />
          {!profile && (
            <>
              <div className="fields">
                {[
                  [t("Margin", "页边距"), margin, mm],
                  [t("Gutter", "装订线"), binding, gutter],
                ].map(([name, val, set]) => (
                  <label key={String(name)}>
                    {String(name)}
                    <div>
                      <input
                        type="number"
                        min="0"
                        aria-label={String(name)}
                        value={Number(val)}
                        onChange={(e) => (set as (n: number) => void)(Number(e.target.value))}
                      />
                      mm
                    </div>
                  </label>
                ))}
              </div>
              <select aria-label="Anchor" value={anchor} onChange={(e) => detect(e.target.value)}>
                <option value="none">{t("Bounds only", "仅检查边界")}</option>
                <option value="first">{t("Align first line", "首行对齐")}</option>
                <option value="leftmost">{t("Align leftmost text", "最左文字对齐")}</option>
              </select>
            </>
          )}
          <FilePick
            title={t("Earlier PDF (optional)", "旧版 PDF（可选）")}
            accept=".pdf"
            file={baseline}
            set={setBaseline}
          />
          {word && (
            <>
              <button
                className="secondary"
                disabled={!!busy}
                onClick={() => perform("plan", t("Preview", "预览改动"))}
              >
                <ScanLine />
                {t("Preview changes", "预览改动")}
              </button>
              {plan && (
                <>
                  <details open>
                    <summary>
                      {plan.changes.length} {t("changes", "项改动")}
                    </summary>
                    {plan.changes.map((c, i) => (
                      <p key={i}>
                        {c.target} · {c.property}
                        <br />
                        {JSON.stringify(c.before)} → {JSON.stringify(c.after)}
                      </p>
                    ))}
                  </details>
                  <button className="secondary" disabled={!!busy} onClick={() => perform("apply", "DOCX")}>
                    <Check />
                    {t("Save formatted copy", "排版另存")}
                  </button>
                </>
              )}
            </>
          )}
          <button
            className="secondary"
            disabled={!!busy}
            onClick={() => perform(pdf ? "audit" : "publish", pdf ? "HTML" : "ZIP")}
          >
            <FileCheck2 />
            {pdf ? t("Review PDF", "复核 PDF") : t("Publish package", "生成交付包")}
          </button>
          {!pdf && (
            <p>
              {t("Word, PDF and layout review using ", "生成 Word、PDF 和复核报告。使用 ")}
              {engines?.platform === "win32" ? "Microsoft Word" : "LibreOffice"}.
            </p>
          )}
        </>
      )}
      <p>{t("Use external engines only with trusted documents.", "仅用外部引擎处理可信文稿。")}</p>
    </aside>
  );
}
