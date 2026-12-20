import { useState } from "react";
import { GitCompareArrows } from "lucide-react";
import { type Block, call, withUploads } from "./api";
import { FilePick } from "./widgets";
import type { Props } from "./inspector";

type Difference = { change: string; before: Block | null; after: Block | null };
type Page = { changes: Difference[]; total: number; next_cursor: number | null };
export function Comparison({ doc, t, busy, run }: Pick<Props, "doc" | "t" | "busy" | "run">) {
  const [file, choose] = useState<File>();
  const [shown, show] = useState<{ file: File; text?: string; page: Page; cursor: number }>();
  const result = shown && shown.file === file && shown.text === doc.text ? shown : undefined;
  const labels: Record<string, string> = {
    inserted: t("Added", "新增"),
    removed: t("Removed", "删除"),
    moved: t("Moved", "移动"),
    edited: t("Edited", "修改"),
    moved_edited: t("Moved and edited", "移动并修改"),
  };
  const title = t("Compare text", "比较正文");
  function compare(cursor = 0) {
    if (!file) return;
    void run(title + " · " + doc.name, async () => {
      const page = await withUploads(async (send) => {
        const key = doc.key || (await send(doc.ext, new Blob([doc.text || ""])));
        const earlier = await send(doc.ext, file);
        return call<Page>("compare", { key, earlier, cursor });
      });
      show({ file, text: doc.text, page, cursor });
    });
  }
  return (
    <>
      <h4>
        <GitCompareArrows />
        {title}
      </h4>
      <FilePick
        title={t("Earlier version", "选择旧稿") + " (" + doc.ext + ")"}
        accept={doc.ext}
        file={file}
        set={choose}
      />
      {file && (
        <button className="secondary" disabled={!!busy} onClick={() => compare()}>
          {title}
        </button>
      )}
      {result && (
        <section className="comparison">
          <p aria-live="polite">
            {result.page.total} {t("block changes", "处段落变化")}
          </p>
          {result.page.changes.map(({ before, after, change }, index) => (
            <div key={index}>
              <strong>
                {labels[change]} · {before && before.paragraph + 1}
                {before && after && " → "}
                {after && after.paragraph + 1}
              </strong>
              {before && change !== "moved" && <del>{before.text}</del>}
              {after && <ins>{after.text}</ins>}
            </div>
          ))}
          <div className="pager">
            {result.cursor > 0 && (
              <button disabled={!!busy} onClick={() => compare(0)}>
                {t("First", "首页")}
              </button>
            )}
            {result.page.next_cursor !== null && (
              <button disabled={!!busy} onClick={() => compare(result.page.next_cursor!)}>
                {t("Next", "下一页")}
              </button>
            )}
          </div>
        </section>
      )}
    </>
  );
}
