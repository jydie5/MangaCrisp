# Reading large ZIP and CBZ books

These changes are for local development builds. Existing library entries and
previously extracted pages remain usable without conversion.

For a single-volume ZIP or CBZ of at least 128 MiB, or more than 1,500 MiB of
expanded images, the desktop library keeps one managed archive and its cover.
It checks the image entries and their CRCs before replacing a book. Opening the
book materializes pages on demand. Desktop multi-volume groups keep their
existing import behavior. The iPhone development build uses a small index
alongside the managed archive and limits each image to 80 MiB and each book to
4,000 images and 16 GiB of expanded images.

The WebDAV download limit for ZIP and CBZ is 8 GiB, also the iPhone local
import limit for these formats. Other file types retain their earlier limits.
Available space and temporary downloads can still limit imports.

During a transfer, servers supporting byte ranges and strong ETags can show
a standard ZIP's original pages early. Use the side buttons, edge clicks, or
arrow keys on desktop. On iPhone, tap the sides, flick, or use the slider.
Finishing the download opens the verified book at the last manually viewed
page if the version and page count match. A pending request or a cancelled
transfer does not advance the reading position. For ZIP64 or incompatible
servers, wait for the normal import. Spreads, correction, and bookmarks are
available in the regular reader.

For platform checks, use generated pages and an isolated shelf. Test a book
above 800 MB, reverse at the last page, relaunch with the source offline, and
verify that cancelling an update leaves the previous book and its reading
position intact. Repeat with the WebDAV server returning a different revision.
Remove test books, superseded builds and intermediate files after verification.
