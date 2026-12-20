"""Optional Word automation for trusted local documents in interactive sessions."""

from pathlib import Path


def publish(path: Path, pdf: Path, insert: Path | None, bookmark: str | None):
    import pythoncom
    from win32com.client import DispatchEx

    pythoncom.CoInitialize()
    app = None
    doc = None
    try:
        app = DispatchEx("Word.Application")
        app.Visible = False
        app.DisplayAlerts = 0
        app.AutomationSecurity = 3
        doc = app.Documents.Open(str(path), False, False, False)
        if insert and bookmark:
            if not doc.Bookmarks.Exists(bookmark):
                raise ValueError("Unknown bookmark")
            target = doc.Bookmarks(bookmark).Range
            target.Text = ""
            target.InsertFile(
                str(insert.resolve()), ConfirmConversions=False, Link=False, Attachment=False
            )
        doc.Repaginate()
        doc.Fields.Update()
        for toc in doc.TablesOfContents:
            toc.Update()
        for figures in doc.TablesOfFigures:
            figures.Update()
        doc.Repaginate()
        for toc in doc.TablesOfContents:
            toc.UpdatePageNumbers()
        doc.Save()
        doc.Close(0)
        doc = None
        doc = app.Documents.Open(str(path), False, True, False)
        doc.Repaginate()
        doc.ExportAsFixedFormat(str(pdf), 17)
    finally:
        try:
            if doc is not None:
                doc.Close(0)
        finally:
            try:
                if app is not None:
                    app.Quit(0)
            finally:
                pythoncom.CoUninitialize()
