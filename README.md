# Quran Caption Fast

The official Quran Caption app (3.8.82) with faster video export. Everything else is the same app.

## What is faster

| Problem in the original | Fix |
|---|---|
| The 4 hidden capture windows crash at the start of every export, so captions are captured one at a time | The windows now wait for the export list to load, so 4 captures run at once |
| Each copy of a blank picture takes about 0.6 s (1,576 copies = 16 minutes) | Copies are done 200 at a time in the background: seconds instead of minutes |
| Every captured picture waits for log and progress messages to reach the main window | Those messages are sent without waiting |

## How to build it on GitHub (nothing to install on your PC)

1. Sign in at github.com and create a new repository, for example `quran-caption-fast`.
   Public is best: GitHub builds are free and unlimited for public repositories.
2. In the new repository, click **uploading an existing file**. Drag in everything that is inside this folder:
   the `.github` folder, the `fast-export` folder and this `README.md`. Click **Commit changes**.
3. Open the **Actions** tab, click **Build Quran Caption Fast** on the left, then **Run workflow**.
   The build takes about 30 to 45 minutes.
4. When it shows a green tick, open the run. Under **Artifacts**, download **Quran-Caption-Fast-Windows**.
5. Unzip it anywhere, for example `Documents\Quran Caption Fast`, and open **Quran Caption Fast.exe**.

## Good to know

- It is a portable app: no installer and no administrator rights. Your normal Quran Caption stays installed.
- It uses the same projects and settings as your normal Quran Caption. Don't run both at the same time.
- YouTube upload and usage statistics are off in this build, because they need the developer's private keys.
- Windows may show "Windows protected your PC" the first time, because the build isn't signed.
  Click **More info**, then **Run anyway**.
- The fixes are applied by `fast-export/apply_fast_export.py` to an exact version of the official source.
  If any fix no longer fits, the build stops instead of making a broken app.
