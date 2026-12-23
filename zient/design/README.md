# The login screen, drawn before it is written

Three stills at the size the machine runs at, 1280x800, drawn by
`draw_login.py`:

- `login-picture.png` - a person whose account has a picture
- `login-initials.png` - the same person with no picture: initials, which the
  base's greeter does not do
- `login-live.png` - the live medium, where there is no person at all

Nothing on them is code yet. They exist so the layout can be judged as a
picture before a build is spent on it.

## The numbers, once

Everything below is a multiple of the 8px grid, and nothing is placed by eye.

| | |
| --- | --- |
| grid | 8 |
| content column | 360 wide, centred (x 460-820) |
| corner radius | 10 (fields, chips) |
| clock time | top 88, Inter Medium 44 |
| clock date | top 140, Inter Regular 15, secondary |
| avatar | 112 circle, top 232 |
| name | top 376, Inter SemiBold 26 |
| password field | top 440, 360x44, radius 10, focus ring in the accent gold |
| controls | top 512, two 44x44 chips 8 apart: keyboard layout, power |
| text | #EFECE6 |
| secondary text | #A7A096 |
| faint text and glyphs | #807A72 |
| accent | #D8A657, focus ring only |
| field fill | rgba(18,15,12,190) |
| field border | rgba(255,255,255,31) |

The wall is behind all three, blurred 13px and dimmed 46% with a vignette. It is
still our wall and still the same picture as the desktop, but it is not
competing with a name and a password field for the same pixels. Both of the
systems he named do this, and it is why their login screens read at a glance.

## What is not here

No session picker, no user list, no fingerprint, no accessibility controls, and
no element that exists only to decorate. The three controls are the three things
a person needs on this screen: type a password, change the keyboard layout, or
turn the machine off.

## The sample picture

`avatar-sample.jpg` is "Portrait of the Boy Eutyches" from the Metropolitan
Museum of Art (object 547951), public domain. It is a stand-in for the person's
own picture and is not part of any image we ship.
