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

The wall is behind all of them, sharp and dimmed 10% - it is our wall and the
wall is the reason the screen exists. What keeps the type readable is a local
scrim behind the person, the name and the field, not a full-screen blur: enough
contrast under the text, with the wall still legible around it. That is the
Windows behaviour rather than the Mac one, and `login-picture-clear.png` is the
same screen with no treatment at all so the difference can be judged.

The amount of scrim is a setting, and it follows the system's own transparency
preference rather than inventing a second one.

## The way back in

Three more stills, because a person locked out needs a route that does not end
in erasing the machine:

- `login-hint.png` - the question mark beside the field, open, showing the hint
  the person wrote when they made the account
- `login-failed.png` - a wrong password, with the attempts left
- `login-reset.png` - what it takes to set a new password: a recovery key, or
  another administrator on the same machine

## What is not here

No session picker, no user list, no fingerprint, no accessibility controls, and
no element that exists only to decorate. The three controls are the three things
a person needs on this screen: type a password, change the keyboard layout, or
turn the machine off.

## The sample picture

`avatar-sample.jpg` is "Portrait of the Boy Eutyches" from the Metropolitan
Museum of Art (object 547951), public domain. It is a stand-in for the person's
own picture and is not part of any image we ship.
