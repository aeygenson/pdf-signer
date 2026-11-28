User's live check on KDE/Wayland (HiDPI) of the intermediate checkpoint: placing typed signatures works very well; the Manage signatures dialog is good. One defect, fix it first:

1. The "Signature" toolbar MENU rows are squashed: the two-line text (label + kind) is cut off and unreadable. Cause seen in pdf_signer/ui/signature_menu.py `_add`: each row is a flat QPushButton with a QHBoxLayout and a QLabel "label\nkind"; a QPushButton keeps its style's single-line height, so the content is clipped. Fix the class, not the number:
   - Make the row a proper widget whose height comes from its content (not a QPushButton), for example a small QWidget/QFrame with its own hover/pressed highlight, keyboard navigation (Up/Down/Enter in the menu) and the click handler; or a QWidgetAction whose widget's sizeHint is respected.
   - Layout per row: signature thumbnail on the left at a readable size (about 40-48 logical px high, DPR-sharp, aspect kept, max width ~160 px), then the label in normal font on the first line and the kind (Signature / Initials) smaller and dimmed on the second line, the hotkey right-aligned; nothing elided unless the label is very long (then elide with a tooltip showing the full text).
   - Test with PIXELS/geometry, at DPR 1 and 1.5 (offscreen subprocess like the thumbnail probe): for each row the title label's actual height >= its sizeHint height (no clipping) and the row height >= thumbnail height + padding; menu grab shows both text lines (non-background pixels in both line areas). Long Cyrillic labels too.

2. Decisions on your three open points (round-01/03-developer notes), all as you recommended:
   a. Scan straighten: use the signed correction directly (-4 degrees corrects a sheet rotated +4 degrees); align the UI text, design line and test.
   b. Accept the full loader ID range in the overlay validator (align the limits).
   c. Very tall initials: raise the initial width to 12 pt whenever the page can hold the proportional height.

3. Then continue with step 8 (scan dialog) and step 9 (finish), one careful step at a time. The final live check comes after the reviews.