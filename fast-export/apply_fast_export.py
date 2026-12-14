"""Apply the "Quran Caption Fast" export fixes to a Quran Caption source tree.

Usage: python apply_fast_export.py <path-to-QuranCaption-checkout>

Every replacement must match exactly once; otherwise the script stops with an
error, so a changed upstream file can never be patched silently in the wrong place.

Fixes:
1. Parallel capture crash: capture worker windows looked up their export entry
   before the exports list had finished loading ("Cannot read properties of
   undefined (reading 'finalFilePath')"), so every export fell back to capturing
   one picture at a time. Workers now wait for the list (with retries).
2. Blank picture copies: each copy was its own round trip to the app backend
   (plus two path joins and a progress event), about 0.6 s each. Copies now go
   to a new backend command in batches of 200 that runs off the main thread.
3. Per-picture overhead: info log lines and progress events no longer block the
   capture loop while the main window is busy.
"""

import sys
from pathlib import Path


def patch(root: Path, rel: str, edits):
    path = root / rel
    text = path.read_text(encoding="utf-8")
    crlf = "\r\n" in text
    if crlf:
        text = text.replace("\r\n", "\n")
    for old, new in edits:
        count = text.count(old)
        if count != 1:
            raise SystemExit(
                f"[fast-export] {rel}: expected 1 match, found {count} for:\n{old[:300]}"
            )
        text = text.replace(old, new)
    if crlf:
        text = text.replace("\n", "\r\n")
    path.write_text(text, encoding="utf-8", newline="")
    print(f"[fast-export] patched {rel} ({len(edits)} edits)")


WORKSPACE = "src/routes/exporter/ExporterWorkspace.svelte"

WORKSPACE_EDITS = [
    # 1. Worker windows: wait for the exports list instead of crashing.
    (
        "\t\texportData = ExportService.findExportById(Number(id))!;\n\t}",
        "\t\t// Quran Caption Fast: the exports list loads asynchronously at startup, so a\n"
        "\t\t// capture worker can get here before it is ready. Wait for it instead of crashing.\n"
        "\t\tlet foundExport = ExportService.findExportById(Number(id));\n"
        "\t\tfor (let attempt = 0; !foundExport && attempt < 40; attempt++) {\n"
        "\t\t\tawait new Promise((resolve) => setTimeout(resolve, 250));\n"
        "\t\t\tawait ExportService.loadExports();\n"
        "\t\t\tfoundExport = ExportService.findExportById(Number(id));\n"
        "\t\t}\n"
        "\t\tif (!foundExport) throw new Error(`Export ${id} not found in exports list`);\n"
        "\t\texportData = foundExport;\n"
        "\t}",
    ),
    # 2. Batched copies through one backend command per 200 files.
    (
        "\t\tfor (let index = 0; index < jobs.length; index++) {\n"
        "\t\t\tconst job = jobs[index];\n"
        "\t\t\tawait duplicateScreenshot(job.sourceFileName, job.targetFileName, subfolder);\n"
        "\t\t\tonProgress(index + 1, job.timing);\n"
        "\t\t}\n",
        "\t\t// Quran Caption Fast: copy in batches with one backend call each.\n"
        "\t\tconst sep = exportCacheFolder.includes('\\\\') ? '\\\\' : '/';\n"
        "\t\tconst pairs: [string, string][] = jobs.map((job) => {\n"
        "\t\t\tconst sourceDir =\n"
        "\t\t\t\tsubfolder && !job.sourceFileName.toString().includes('blank')\n"
        "\t\t\t\t\t? exportCacheFolder + sep + subfolder\n"
        "\t\t\t\t\t: exportCacheFolder;\n"
        "\t\t\tconst targetDir = subfolder ? exportCacheFolder + sep + subfolder : exportCacheFolder;\n"
        "\t\t\treturn [\n"
        "\t\t\t\tsourceDir + sep + job.sourceFileName + '.png',\n"
        "\t\t\t\ttargetDir + sep + job.targetFileName + '.png'\n"
        "\t\t\t];\n"
        "\t\t});\n"
        "\t\tconst chunkSize = 200;\n"
        "\t\tfor (let index = 0; index < jobs.length; index += chunkSize) {\n"
        "\t\t\tconst end = Math.min(index + chunkSize, jobs.length);\n"
        "\t\t\ttry {\n"
        "\t\t\t\tawait invoke('copy_files_batch', { pairs: pairs.slice(index, end) });\n"
        "\t\t\t} catch (error) {\n"
        "\t\t\t\tconsole.warn('copy_files_batch failed, copying one by one:', error);\n"
        "\t\t\t\tfor (let k = index; k < end; k++) {\n"
        "\t\t\t\t\tawait duplicateScreenshot(jobs[k].sourceFileName, jobs[k].targetFileName, subfolder);\n"
        "\t\t\t\t}\n"
        "\t\t\t}\n"
        "\t\t\tonProgress(end, jobs[end - 1].timing);\n"
        "\t\t}\n",
    ),
    # 3a. Info logs: send without waiting for the main window.
    (
        "\t\tawait emitTo('main', EXPORT_LOG_EVENT, payload);\n\t}",
        "\t\t// Quran Caption Fast: info lines are sent without blocking the capture loop.\n"
        "\t\tif (level === 'info') {\n"
        "\t\t\tvoid emitTo('main', EXPORT_LOG_EVENT, payload).catch(() => undefined);\n"
        "\t\t\treturn;\n"
        "\t\t}\n"
        "\t\tawait emitTo('main', EXPORT_LOG_EVENT, payload);\n"
        "\t}",
    ),
    # 3b. Progress: look the main window up once and do not wait for the send.
    (
        "\t\t(await getAllWindows()).find((w) => w.label === 'main')!.emit('export-progress-main', payload);\n",
        "\t\t// Quran Caption Fast: look up the main window once.\n"
        "\t\tif (!fastMainWindow) fastMainWindow = (await getAllWindows()).find((w) => w.label === 'main');\n"
        "\t\tvoid fastMainWindow?.emit('export-progress-main', payload).catch(() => undefined);\n",
    ),
    (
        "\tasync function emitProgress(progress: ExportProgress) {\n",
        "\tlet fastMainWindow: Awaited<ReturnType<typeof getAllWindows>>[number] | undefined;\n\n"
        "\tasync function emitProgress(progress: ExportProgress) {\n",
    ),
]

FILES_RS = "src-tauri/src/commands/files.rs"

FILES_EDITS = [
    (
        "    fs::copy(&src, &dst).map_err(|e| format!(\"Failed to copy file: {}\", e))?;\n"
        "    Ok(())\n"
        "}\n",
        "    fs::copy(&src, &dst).map_err(|e| format!(\"Failed to copy file: {}\", e))?;\n"
        "    Ok(())\n"
        "}\n"
        "\n"
        "/// Quran Caption Fast: copy many files in one call, off the main thread.\n"
        "#[tauri::command]\n"
        "pub async fn copy_files_batch(pairs: Vec<(String, String)>) -> Result<(), String> {\n"
        "    tauri::async_runtime::spawn_blocking(move || {\n"
        "        for (source, destination) in pairs {\n"
        "            let src = path_utils::normalize_output_path(&source);\n"
        "            let dst = path_utils::normalize_output_path(&destination);\n"
        "            if let Some(parent) = dst.parent() {\n"
        "                fs::create_dir_all(parent)\n"
        "                    .map_err(|e| format!(\"Failed to create directory: {}\", e))?;\n"
        "            }\n"
        "            fs::copy(&src, &dst).map_err(|e| format!(\"Failed to copy {}: {}\", source, e))?;\n"
        "        }\n"
        "        Ok::<(), String>(())\n"
        "    })\n"
        "    .await\n"
        "    .map_err(|e| e.to_string())?\n"
        "}\n",
    ),
]

INVOKE_RS = "src-tauri/src/app/invoke.rs"

INVOKE_EDITS = [
    (
        "        commands::files::copy_file,\n",
        "        commands::files::copy_file,\n        commands::files::copy_files_batch,\n",
    ),
]


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python apply_fast_export.py <QuranCaption checkout>")
    root = Path(sys.argv[1])
    patch(root, WORKSPACE, WORKSPACE_EDITS)
    patch(root, FILES_RS, FILES_EDITS)
    patch(root, INVOKE_RS, INVOKE_EDITS)
    print("[fast-export] all fixes applied")


if __name__ == "__main__":
    main()
