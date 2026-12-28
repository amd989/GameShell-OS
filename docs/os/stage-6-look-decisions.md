# Stage 6, part 3: D.E.O.T.'s look. Decisions made while building

Approved by the owner on 2026-12-28 from a preview and a short description. After each decision, in italics: what it
costs if it is wrong.

1. **Two themes come with the launcher, `D.E.O.T.` and `D.E.O.T. Light`; the classic look stays the default.** They are
   ordinary theme folders in 0.5's layout. *About 1.2 MB on everyone's card.*
2. **The font is Play Bold,** the closest of the free fonts in Debian (Play and Jura were tried). Eurostile is commercial
   and its two files in `launcher_deot` were not taken over. *A slightly different lettering.*
3. **The light version is ours,** made from the dark one. The one D.E.O.T. V2 had is not in `launcher_deot`, and its forum
   page gives no source and no license. *It does not look like theirs.*
4. **No boot picture.** It is part of the kernel, so a theme cannot change it, and D.E.O.T.'s has no known license. *Someone
   who misses it.*
5. **A theme can have its own words (`words.ini`), in English only.** A line that lacks a place for a number or a name is
   not used, because its sentence would break. *Other languages keep their words, as in D.E.O.T., which was English.*
6. **A theme's `background.png` is shown behind every page, from the page's corner, as on 0.5,** and as wide as the picture on
   a TV. We had missed this part of 0.5 until now. *None.*
7. **A colour that cannot be told from what it is drawn on gives way to the text's colour** (`Theme.seen`), for the storage
   bars, the volume bars, the keyboard's cursor and the border of messages. The classic look is unchanged: its approved
   pictures still match. *A theme that wants invisible bars does not get them.*
8. **D.E.O.T.'s manners are not part of the look:** its lists went around at the ends and jumped with Left and Right. *Someone
   who misses them.*
9. **A picture in a theme with more dots than full HD is not loaded** (other kinds than PNG: more than 500 kB). It would take
   the memory the games need. *A theme with a photo as its background shows its plain colour instead.*
10. **A theme from the GAMES drive replaces the kept copy only after it has worked once.** One that is refused, or ends the
    menu, is not there at the next start. *None.*
