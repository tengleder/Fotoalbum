# Fotoalbum User Guide

Welcome to **Fotoalbum**! This program helps you browse all your photos at a
relaxed pace, quickly find pictures by date, and organize beautiful photo
albums — with no technical knowledge required.

To make finding your way around effortless, each of the five tabs at the top
has its own calm color:

- **Blue — "Viewer":** Browse your photos and albums calmly.
- **Warm amber — "Albums":** Create and organize photo albums.
- **Teal — "People":** Optionally scan photos 100% locally for faces and filter
  them live with sliders (min. face size, max faces, and strictness).
- **Purple — "Slideshow":** Play any album with smooth crossfade transitions
  and large playback buttons (music file selection prepared).
- **Slate — "Settings":** Choose your photo folders, comfortable text size,
  language, and safety options.

The photos and people in the pictures of this guide were created with artificial
intelligence (AI) and are entirely fictional.

## 100% private — your photos stay yours

- **No registration, no account:** Launch and use immediately — no sign-up,
  login, or subscription required.
- **No cloud, fully offline:** All photos, catalogs, albums, and thumbnails
  stay strictly on your own computer. Nothing is uploaded, tracked, or sent to
  any server.
- **Full data control:** You choose where your photos and SQLite databases
  live. Original folders are read-only by default, and everything can be backed
  up in open, standard `.tar` and SQLite formats at any time.
- **Free & open source:** No ads, no telemetry, no vendor lock-in
  (GNU GPL v3.0).

## 1. "Viewer" tab (blue) — Browse photos & albums

![Fotoalbum main window — Viewer tab in English](images/gui-main-en.png)

The **newest photos always appear at the top**.

- **View all pictures or one album:** In the blue bar at the top, choose
  either **All pictures** or any single album. Click **Show all pictures** at
  any time to jump straight back to your whole collection — or click
  **♥ Favorites** to open your automatic **Meine Favoriten** album directly.
- **Make previews larger or smaller:** Use **Smaller**, **Larger**, or the
  slider to adjust tile size — right up to large preview cards. Every photo
  fits completely inside its card with no cropped heads or edges.
- **Jump back in time (red line):** On the right edge you will see years and
  months. The **thick red line** with its date label shows exactly where you
  are. Click any year or drag the red bar up or down.
- **Filter by date range:** Check **Limit date range**, pick a **From:** start
  date and a **To:** end date. On the right you will immediately see how many
  pictures match. Click **Show all** to clear the filter.

## 2. View a single photo full-size

![Single-photo viewer with original image and Back button](images/gui-viewer-en.png)

- Click any picture in the **Viewer** or **People** tab once (or click **Full
  window**) to open it large and sharp. In the **Albums** tab, **double-click** a
  picture instead, because a single click marks it for removal there.
- Step through photos using **← Previous** and **Next →** (or the left/right
  arrow keys on your keyboard).
- **Straighten sideways photos (Rotate 90°):** Is a picture sideways or upside
  down? Click **Rotate 90°** in the top bar (or press **R**; **Shift + R**
  rotates left). Your chosen orientation is saved immediately across every grid,
  full-size view, and Slideshow — **your original file on disk is never
  modified**.
- **Picture details and your own note (Info & Note):** Click **Info & Note** in
  the top bar (or press **I**) to see the folder, date, size, and albums of a
  picture. Below, write a note, such as who is in the picture. Click **Save
  note** or simply move on — your note is saved automatically. Notes stay on
  your computer, but they are included in a backup: keep this in mind before
  giving a backup to someone else.
- **Favorites (♥):** Click **♡ Favorite** in the top bar (or press **F**) to
  mark a picture with a crisp red **♥** badge. Fotoalbum automatically creates
  the **Meine Favoriten** album, ready to open from the Viewer, **Albums**
  (including export), or the **People** album filter. Clicking again removes
  it from Favorites without touching your original photo.
- Click the blue **← Back to overview** button (or press **Esc** in the top
  left of your keyboard) to return immediately.

## 3. "Albums" tab (warm amber) — Create & manage your own albums

![Fotoalbum Albums tab with selected album](images/gui-albums-en.png)

Think of an album like a **bookmark**: no photo is duplicated, copied, or
changed. The same photo can appear in several albums at once.

- **Create a new album:** Click **+ New album...** on the left and enter a name
  (for example, *"Summer Vacation"* or *"Grandkids"*).
- **Create albums automatically from subfolders:** If your photos are already
  organized into subfolders, click **Albums from subfolders** on the left.
  Fotoalbum first shows a list, and you choose with check marks which albums are
  created. Click a row to set or remove its check mark:
  - Folders with a name (such as *Salzburg 2014*) become their own albums. If a
    name occurs several times, the parent folder is added in front.
  - Folders that consist only of a date are combined into **one album per month**
    (such as *2014-05*), even if there is only a single photo.
  - Small folders with a name are not checked. Change the limit at **Named folders
    from (pictures)**.
  - Click **Create albums** to start, or **Cancel** to leave everything as it is.
- **Tidy up albums:** Do you have many albums that consist only of a date? Click
  **Tidy up albums...** on the left. Fotoalbum lists albums that were created from
  folders and have not been changed since:
  - The checked albums are listed first. The **Note** column shows the reason, such
    as *Date only*.
  - Would you like to keep an album? Click its row to remove the check mark.
  - Click **Delete selected albums** and then **Yes** to delete the checked albums.
    **Your photos, notes, and favorites are kept**, and a backup copy of the
    database is saved first.
  - Then click **Albums from subfolders** to create the monthly albums.
- **Find an album:** All albums are sorted alphabetically. Type part of the name into
  **Search album...** above the list.
- **Add or change pictures:** Click **+ Add pictures...** on the right. A large
  picker dialog opens that works just like the Viewer:
  - Clicking a photo adds a **green check mark** (included in the album).
    Clicking it again removes the check mark.
  - Pictures already in the album have a **brown frame** and the label **In
    album**. Clicking one changes the label to **Will be removed** (red frame);
    clicking again undoes this.
  - The top right shows how many pictures are already in the album, new, or going
    to be removed.
  - **Bottom left — Cancel:** Discards all changes; the album stays unchanged.
  - **Bottom right — Apply:** Saves your selection into the album.
- **Remove pictures from an album:** Click one or more pictures in the album
  (**red cross**). Click **Remove from album** (or press **Del**). If you
  clicked by mistake, **Undo** immediately brings the removed pictures back.
- **Export album (copy):** Want to share an album or put it on a USB stick?
  Click **Export album...** on the left and choose a destination folder — the
  new subfolder name defaults to the album name. Fotoalbum copies all photos
  into that folder while leaving your **original photos completely untouched**.
  The original files are copied as they are, so your rotations and notes are not
  part of the copies.
  When done, click **Open folder** to view the exported files right away.
- **Rename or delete an album:** Use **Rename...** or **Delete album** on the
  left. **Your original photos on disk are always kept safe.**

## 4. "People" tab (teal) — Find photos with faces

![Fotoalbum People tab in English](images/gui-people-en.png)

In the teal **People** tab, Fotoalbum can scan your photos 100% locally on
your computer to find pictures containing faces. It does **not** identify or
name individuals and stores **no biometric faceprints** — only the count,
relative box size, and detection score of detected faces.

### Step 1: Scan photos once (“Find people”)

Click **Find people** in the top right. A progress bar shows progress, and
**Cancel** stops safely at any time.

**Important:** This button only scans **new, modified, or not-yet-scanned**
photos. Once every photo has been scanned, clicking it again skips scanning and
shows *"All pictures have already been scanned for faces."* Moving the sliders
**never** requires clicking **Find people** again.

### Step 2: How the filter controls work (instant updates)

At the top, **Found: X pictures (Y of Z scanned)** shows how many already
scanned photos match right now. Moving any slider or changing strictness
updates the grid **immediately**. Defaults are **Album: All pictures**, **Min. face size: 5%**,
**Max faces: Any**, and **Strictness: Normal**.

| Control | Left / looser | Right / stricter | Default |
| --- | --- | --- | --- |
| **Album** | — (dropdown) | Limit to an existing album or *All pictures* | **All pictures** |
| **Min. face size** | **More pictures** — includes smaller distant faces (down to 2%) | **Fewer pictures** — close-ups only (up to 30%) | **5%** |
| **Max faces** | **Fewer pictures** — solo portraits (*up to 1*) or small groups | **More pictures** — up to 10 faces or *Any* (no limit) | **Any** |
| **Strictness** | **Loose** — more pictures (including angled faces) | **Strict** — fewer pictures (very clear faces only) | **Normal** |

- **Album (dropdown — default: All pictures):**
  Choose any existing album (for example *"Summer 2025"*) to show only faces
  found **inside that album**. Click **Show all pictures** right next to the
  dropdown to return to your entire photo collection in one click.

- **Min. face size (2% to 30% — default: 5%):**
  Sets how wide a face must be as a percentage of the **entire photo width**.
  On a 10 cm wide print, **5%** is about a 0.5 cm wide face, while **30%** is
  about 3 cm wide (nearly a third of the entire photo width!).
  - **Sliding left** shows **more** pictures because smaller, more distant
    faces are included.
  - **Sliding right** shows **far fewer** pictures — close-up portraits only.
  - Faces smaller than this threshold are also excluded from the **Max faces**
    count.
- **Max faces (up to 1 … up to 10 or Any — default: Any):**
  Caps the **maximum number of detected faces per photo**, filtering out large
  crowds at events or street scenes:
  - **Sliding left** narrows results: **up to 1** keeps solo portraits,
    **up to 2** keeps individuals and couples, and **up to 3–4** keeps small
    family groups.
  - **Sliding right** allows larger groups all the way to **Any** (no upper
    limit).
- **Strictness (Loose / Normal / Strict — default: Normal):**
  Controls how certain Fotoalbum must be that a detected region really is a
  face:
  - **Loose:** Finds more photos, including angled or slightly shadowed faces.
    Occasionally it may also match faces on posters, statues, or screens.
  - **Normal:** Recommended balanced default for most collections.
  - **Strict:** Keeps only very clear, unmistakable faces — ideal when you want
    as few false matches as possible.
- *Important difference:* The **Picture size** slider (**Smaller** / **Larger** /
  **Full window**) directly below the teal panel does **not** affect face
  filtering; it only adjusts the on-screen preview thumbnail size.

### Practical examples

| What do you want to see? | Album | Min. face size | Max faces | Strictness |
| --- | --- | --- | --- | --- |
| Every photo with people | **All pictures** | **2% – 4%** | **Any** | **Loose** |
| Everyday family & vacation shots | **All pictures** | **5%** | **Any** | **Normal** |
| Only people inside one album | e.g. **Vacation** | **5%** | **Any** | **Normal** |
| Solo portraits & couples only | **All pictures** (or album) | **8% – 12%** | **up to 2** | **Normal** or **Strict** |
| Close-ups only | **All pictures** (or album) | **15% – 25%** | **up to 3** | **Strict** |

### Step 3: Save selection to an album (“Save to album...”)

Click **Save to album...** to store the currently visible photos in a regular
bookmark album (default name **People**). If the album already exists, you can
choose **Add** or **Replace** its contents. Original photos on disk stay
completely untouched.

## 5. "Slideshow" tab (purple) — Play albums with smooth blending

![Fotoalbum Slideshow tab in English](images/gui-slideshow-en.png)

In the purple **Slideshow** tab, sit back and enjoy any album with smooth
crossfade transitions:

- **Choose an album:** Pick any album in the top left (for example
  **Meine Favoriten** or **Familienhighlights**).
- **Simple playback controls:** Use **← Previous**, **► Play / Pause**, and
  **Next →** (or **Space** and the **Left / Right** arrow keys). Switching to
  another tab pauses the slideshow automatically.
- **Speed:** Choose **Slow (8 s)**, **Normal (5 s)**, or **Fast (3 s)**.
- **Dynamic:** With this check mark, pictures move very slowly: they become slightly
  larger or smaller and shift a little. A narrow strip at the edge of the photo may
  be hidden while it moves.
- **Show date:** With this check mark, the bottom left corner shows when the photo
  was taken, such as *May 14, 2014*. If the date taken is unknown, no date is shown.
- **Full screen:** Click **Full screen** (or press **F11**) to see only the picture
  on the whole screen and start the slideshow. Press **Esc** or **double-click** to
  return. **Space** and the **arrow keys** still work. While the slideshow is playing
  in full screen, the screen does not switch off by itself.
- Fotoalbum remembers the check marks for **Dynamic** and **Show date**.

![Slideshow in full screen with the date taken](images/gui-fullscreen-en.png)
- **Prepare music:** Click **Add music...** to queue local audio files
  (`.mp3`, `.wav`, `.ogg`, `.flac`, `.m4a`, `.aac`), or **Clear music** to
  remove them. Actual audio playback is prepared cleanly for a future update.

## 6. "Settings" tab (slate) — Folders, backup & safety

![Fotoalbum Settings tab in English](images/gui-settings-en.png)

- **Picture folders:** On first launch, Fotoalbum automatically adds your
  default Windows **Pictures** folder. You can re-add it anytime via
  **Windows Pictures folder**. Use **Add folder...** to include more folders
  (such as an external drive). Keep **Also search subfolders** checked to
  include all folders inside them (recommended), then click **Load pictures**.
  Files stored in
  **OneDrive cloud-only** mode are skipped automatically so nothing hangs or
  downloads unexpectedly. During loading you can click **Cancel** or **Close**
  at any time. If you remove all folders and click **Load pictures** (or
  **Update database**), Fotoalbum asks for confirmation before clearing its
  catalog. Album contents, favorites, notes, and rotations are lost as well, but
  your original photos remain untouched.
- **Removing a folder:** If you remove a folder from the list and click **Load
  pictures**, Fotoalbum no longer shows its pictures. Their album links, favorites,
  notes, and rotations are lost as well. The photos themselves stay on your disk.
- **Renamed or moved photos in Windows?** Fotoalbum treats them as new pictures
  at the next update. Their notes, rotations, favorites, and album links are
  lost. It is best to organize your files in Windows first and create albums and
  notes afterwards.
- **Which image formats are displayed?** JPG, PNG, TIFF, WebP, and **HEIC**
  (common on iPhones). Camera raw files (such as CR2, NEF, ARW, DNG) appear in
  the overview but currently **cannot be displayed**.
- **Do you have files ending in .xmp next to your photos?** Some photo programs
  store keywords in them, for example. Fotoalbum does not read these files and does
  not include them in backups or album exports. Please back them up yourself, for
  example by copying the whole folder.
- **Which date is used?** Always the capture date stored in the photo by the
  camera first. If it is missing, Fotoalbum looks for other dates inside the
  picture and then for a date in the file name (such as
  *IMG-20200506-WA0001.jpg* from WhatsApp). Only if none of these exist, the
  file date is used. **Info & Note** shows where the date comes from.
- **One-time message after switching:** After switching to version 2.14, Fotoalbum
  may report **Modified picture files** once. This concerns iPhone photos and
  photos for which only the file date was known, also after restoring an older
  backup. Click **Update now** to search for
  their capture date again. Albums, notes, and rotations of these photos are kept.
- **Database folder:** Stores Fotoalbum's compact digital catalog and preview
  thumbnails for fast browsing. Your real photos are never modified. On every
  startup, Fotoalbum saves an automatic backup of your picture catalog, albums,
  notes, and rotations inside the **backups** subfolder (keeping the latest 10
  copies). Your photos themselves are not included — use the full backup below
  for that.
- **Display and language:** Switch instantly between **Deutsch** and
  **English** and pick a comfortable text size (up to **16 pt**).
- **Picture deletion (Safety):** **Disabled by default.** Only if you
  explicitly turn this checkbox on will red delete controls appear in the blue
  **Viewer**:
  1. Click **Select pictures to delete**.
  2. Mark one or more photos with a **red cross**.
  3. Changed your mind? Click **Cancel** — all red marks clear immediately and
     nothing is deleted.
  4. Only after clicking **Delete selected** *and* confirming **Yes** are the
     photos permanently deleted from disk and removed from all albums.

  The full-size view then also offers **Delete picture** (or the **Del** key) for
  the single photo, again with a confirmation.
- **Full backup (.tar):** Click **Create backup...** to archive all indexed
  photos plus your catalog, albums, notes, and rotations (excluding the
  regenerable thumbnail cache) into uncompressed `.tar` file(s). Large
  collections are split automatically into **3.5 GB parts** so they fit on
  standard USB drives. Click **Restore backup...** and pick the first part to
  extract photos into a new folder and restore all albums automatically.
  **Important:** the current catalog with your present albums and notes is
  replaced by the backup. Click **Cancel** to stop a restore; everything then
  stays as it was and photos extracted so far are removed again.
- **Danger Zone (reset everything):** At the bottom, the red-bordered **Danger
  Zone** lets you click **Reset databases & cache...** to wipe all saved
  folders, catalog entries, albums, favorites, notes, rotations, face-scan
  results, and cached thumbnails. Fotoalbum requires
  **double confirmation** — there is **no undo**! Your **original photos on
  disk always stay untouched**. The automatic copies in the **backups** subfolder
  are kept as well and still contain your previous albums and notes.

## 7. Don't worry — frequently asked questions

- **"I misclicked — did I lose a photo?"**
  No! While deletion is turned off in Settings, Fotoalbum cannot delete a
  single photo. Even when turned on, it always asks for confirmation (**No** is
  selected by default).
- **"If I delete an album, are my photos gone?"**
  No! Only the bookmark list is removed. All original photos stay right where
  they are on disk.
- **"How do I back up all my photos and albums (e.g. for a new PC)?"**
  Click **Create backup...** in **Settings**. Fotoalbum writes all indexed
  photos, your catalog, and your albums (excluding the thumbnail cache) into
  uncompressed `.tar` file(s), split automatically into **3.5 GB parts**. Use
  **Restore backup...** to restore everything into a new folder.
- **"If I reset in the Danger Zone, are my photos gone?"** No! After double
  confirmation, only the catalog, album lists, notes, rotations, face-scan
  results, and thumbnail cache are wiped (no undo). Your original photos on disk
  stay untouched.
- **"Fotoalbum reports changes to my pictures — what should I do?"**
  Fotoalbum automatically compares your folders with its catalog. For new
  pictures, click **Update now**. If it lists **Pictures no longer found**, click
  **Do not update** first and check whether photos were moved, for example:
  updating removes the notes, favorites, and album links of those pictures. If you
  decline, an amber banner with the button **Update database** appears at the top.
- **"Reset or restore did not work — what now?"**
  Your current database then remains unchanged. Usually another program is using
  the files, such as a second Fotoalbum window or backup software. Close it and
  try again.
- **"Does Fotoalbum save names or biometric faceprints?"**
  No! Face detection in the **People** tab runs completely offline on your PC
  and stores only the count, relative box size, and confidence score — never
  names, cropped faces, or biometric embeddings.
- **"How do I see what the program is doing?"**
  The **status bar** along the bottom edge always explains clearly what is
  happening.
- **"Where are Help, About, and Close?"**
  In the top right corner you will find **About** (version, author, and
  license), **Help** (this guide right inside the app), and **Close** (exits
  safely).
