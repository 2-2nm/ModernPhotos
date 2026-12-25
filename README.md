# Modern Photos

![PYTHON](https://img.shields.io/badge/PYTHON-3.10%2B-3776ab?style=for-the-badge&logo=python&logoColor=white&labelColor=555555)
![UI](https://img.shields.io/badge/UI-PYSIDE6-41cd52?style=for-the-badge&labelColor=555555)
![PLATFORM](https://img.shields.io/badge/PLATFORM-WINDOWS%2010%20%2F%2011-0078d4?style=for-the-badge&labelColor=555555)

A fast, modern photo and video gallery, inspired by the Windows Photos app but with a fresher look.

**Current version: 1.0.4.12.26 EXTENDED** · [Download](https://github.com/2-2nm/ModernPhotos/releases/latest) · [What's new](updates.txt)

<p align="center">
  <img width="48%" alt="Screenshot (2007)" src="https://github.com/user-attachments/assets/89b7673c-34db-4dc5-81f4-e1f15a0b5536" />

  <img width="48%" alt="Screenshot (2008)" src="https://github.com/user-attachments/assets/cf761d21-2510-42b4-8c13-d0c471ff1471" />

</p>

---

## What is it?

Modern Photos is a desktop gallery for Windows that shows the photos and videos in the folders you pick, grouped by day in one smooth grid. Nothing is imported or copied: it reads your folders as they are, and picks up changes when you refresh. Open anything in an immersive viewer, sort things out with favourites and albums, and pack images into the app's own `.npi` format when you want to hide their contents.

Modern Photos is an independent project. It is not affiliated with or endorsed by Microsoft, and it does not use any code or assets from the Windows Photos app.

### Inspired by Windows Photos, but more modern

The layout will feel familiar if you have used the Windows Photos app: a sidebar for browsing, a day-by-day grid in the middle, and a full-window viewer for single items. Modern Photos keeps that familiar structure and brings it up to date:

- **A more modern look**: a frameless window with rounded corners, smooth animations, and dark and light themes with your choice of accent colour
- **Your own window background**: Mica, Acrylic or a picture of your own, with adjustable blur. The Mica and Acrylic effects are drawn by the app, so they also work on Windows 10
- **Works with your folders, not a library**: no import step and no copies, so your files stay where they are
- **More tools in one place**: albums that never touch your files, duplicate and similar photo finders, a built-in editor with filters and markup, and `.npi` packing

## Features

**Gallery**

- Justified grid grouped by day, with a year timeline, search, sort, filter and thumbnail size
- Browse by Photos, Videos, Favourites, Albums, Folders, Dates and Locations (from GPS info)
- **Albums**: your own groups of photos and videos, from any folder. They only exist inside the app, so adding to or removing from an album never moves or deletes a file
- Select mode for bulk delete, copy, move and add to album
- Duplicate photo finder and similar photo finder
- **Randomize date**: give photos a random date within a range you pick, and undo it later
- The sidebar and the Settings category list collapse to icons when the window is small

**Viewer and editor**

- Photos and videos with zoom, slideshow, filmstrip, info / EXIF, rename, rotate, print and set as wallpaper
- Resize a photo by pixels or percentage and save it as a copy (JPG, PNG, TIFF or BMP)
- Editor with crop, adjustments, filters and markup (two pens, highlighter, eraser; freehand, lines and arrows)
- Opens files straight from Explorer through **Open with**

**App**

- Dark and light themes with accent colours, and a window background of your choice (see below)
- Checks for a new version once a day; the installed app can update itself
- FAQ page in Settings

## Supported formats

- **Photos**: JPEG, PNG, WebP, GIF, BMP, TIFF, HEIC / HEIF, AVIF
- **Videos**: MP4, M4V, MOV, MKV, WebM, AVI, WMV, MPG / MPEG, 3GP, MTS / M2TS

AV1 videos need a graphics processor that can decode AV1. Set **Settings > Videos > Hardware acceleration** to *Automatic* and restart the app.

## The `.npi` format

An `.npi` file wraps one photo together with its original name, details and thumbnail. The photo is not compressed or changed, so unpacking gives back the exact original (this does not save disk space).

The current version writes **NPI2**, which scrambles the contents so they can't be read in a text editor. This is obfuscation, **not encryption**, so don't use it to protect secrets. Old NPI1 files still open, and can be rewritten as NPI2 with the `upgrade` command below.

Use **Settings > Files** to pack or unpack a folder.

## Mica and Acrylic

The whole window (around the sidebar, the top bar and behind the photos) can show a see-through background instead of a flat colour. Pick one in **Settings > Personalization > Window background**:

- **Mica (wallpaper)**: your desktop wallpaper, blurred, like Windows 11 Mica. Drawn by the app, so it works on Windows 10 too.
- **Acrylic (manual)**: the frosted-glass look of Windows Acrylic, also drawn by the app.
- **Acrylic (system)**: the real Windows Acrylic blur. It needs Windows 11 with *Transparency effects* turned on; when Windows cannot provide it, the app switches to the manual Acrylic.
- **Picture**: any image of your own.

The blur of Mica and manual Acrylic and how much of the window colour is laid over them can be adjusted with sliders. The sidebar has its own background setting as well.

## Install

**Installer**: download `ModernPhotos-Setup.exe` from the [latest release](https://github.com/2-2nm/ModernPhotos/releases/latest).

**Run from source** (Python 3.10+):

1. `pip install -r requirements.txt`
2. `python run.py [folder]`
3. Click **Add a Folder** in the sidebar to add your photo folders

**Build a Windows app**:

1. Run `build_windows.bat`
2. Open `dist\Modern Photos\Modern Photos.exe`

To build a single `.exe` instead, run `set ONEFILE=1` first; the result is `dist\Modern Photos.exe`.

## Command line

```
python -m modernphotos pack <folder> [-o OUT] [--no-recursive] [--delete-originals] [--random-names]
python -m modernphotos unpack <folder> [-o OUT] [--no-recursive] [--delete-npi]
python -m modernphotos verify <file-or-folder>...
python -m modernphotos info <file>
python -m modernphotos.cli upgrade <file-or-folder>...
python -m modernphotos register [--npi]
python -m modernphotos unregister
```

`dump` and `restore` still work as aliases of `pack` and `unpack`. `--random-names` names the `.npi` files with random 8-digit numbers. `register` adds Modern Photos to Explorer's **Open with** list (`--npi` includes `.npi` files).

## Keys

| Gallery | |
| --- | --- |
| Arrows / Enter | Move / open |
| Space or the circle | Select |
| Ctrl+A / Esc | Select all / clear selection |
| Ctrl+wheel | Thumbnail size |
| Ctrl+E / F5 | Edit / slideshow |
| Ctrl+C / Ctrl+Shift+C | Copy / copy as path |
| Alt+S / Ctrl+B | Share / set as wallpaper |
| F2 / F3 | Rename / open in File Explorer |
| Delete | Delete |
| Ctrl+D / Ctrl+R | Pack / unpack a folder |
| Ctrl+Shift+R | Refresh |
| F11 | Full screen |

| Viewer | |
| --- | --- |
| Left / Right | Previous / next photo; skip back / forward in a video |
| Up / Down / PageUp / PageDown | Previous / next item |
| Space | Next photo; play / pause a video |
| Backspace / Home / End | Previous / first / last item |
| + / - / 0 / 1 | Zoom in / out / fit / 100% |
| R / S / I | Rotate / slideshow / info |
| F2 | Rename |
| Ctrl+C / Ctrl+P / Ctrl+B | Copy / print / set as wallpaper |
| Delete | Delete |
| F or F11 / Esc | Full screen / leave full screen or close |

## Tests

```
pip install pytest
python -m pytest
```

## License

[MIT](LICENSE)
