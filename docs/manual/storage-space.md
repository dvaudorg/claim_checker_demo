[Manual](../MANUAL.md) › [Work together](together.md) › A storage space of your team's own

# A storage space of your team's own

> **In short**
> - Your team gets private online storage, free at a team's size, at Backblaze or Cloudflare, or a folder in your
>   institution's drive (SURFdrive, SURF Research Drive, a Nextcloud). ENLENS fills and reads it by itself.
> - The owner sets it up once, on the *Team* page, in about five minutes. Colleagues join from an invite link, with
>   *Join a team…* in the project menu.
> - Everything is locked on your computer before it leaves it, so the storage company cannot read your work. The owner
>   can remove a colleague or move the team to another storage space at any time.

A **storage space** is room your team rents at a company that keeps files online (technically an *S3 bucket*). ENLENS
puts what you share there and brings in what your colleagues share, by itself, about every ten minutes and soon after
you share something. Nobody installs a sync app or looks for a folder. What the space holds, and what the company can
see: [Privacy](privacy.md#through-a-storage-space-of-your-teams-own).

## Which company

| Choice | For | What to know |
| --- | --- | --- |
| **Backblaze** (*Recommended*) | Most research groups | Free up to 10 GB, no payment card, storage in the EU. Each colleague's key can write only in their own part of the space. |
| **Cloudflare** | Large teams that grow quickly | Free up to 10 GB, and fetching files is always free, so many colleagues joining costs nothing. It asks for a payment card when you switch its storage on, but charges nothing within the free amount. |
| **Your institution's drive** | Teams whose members all have an account at the same drive | No new account anywhere; the files stay at your institution ([below](#your-institutions-drive-surfdrive-surf-research-drive-a-nextcloud)). |

For scale: a corpus of a few hundred PDFs takes 1 to 3 GB.

## Setting it up

The owner does this once, in about five minutes.

1. Open *Team*, under the project's name. A project without a team shows the cards under *Start a team for this
   project*.
2. Pick *A storage space at Backblaze*, *A storage space at Cloudflare* or *Your institution's drive*, and press the
   button under the cards (*Set up at Backblaze…*, *Set up at Cloudflare…* or *Set up in your institution's drive…*).
3. A dialog walks you through numbered steps, one open at a time. Each step has a button that moves on (*I have an
   account*, *I see the key*, *R2 is switched on*, *Next step*) and *Back*. The main button, *Set up the storage
   space*, becomes available at the last step that asks for something.

The dialog gives each company's sign-up address with a *Copy* button rather than a link, so you choose the browser. It
remembers the step you were at while ENLENS stays open, never what you pasted, and asks before Escape or a click
outside it closes it. If the company says it is down for maintenance, try again later: nothing is set up until the end.

### At Backblaze

1. *Make a free Backblaze account*: paste the address in your browser. Choose the region **EU Central** on the sign-up
   form, because it cannot be changed later.
2. *Make a key for ENLENS*: in Backblaze, open *Application Keys* and choose *Generate New Master Application Key*.
3. *Paste the key here*: its *keyID* and its *applicationKey*. ENLENS checks where the storage is (and warns you if it
   is not in the EU), makes a key of its own with only the rights it needs, forgets the one you pasted, makes a private
   storage space and tries it.
4. *Afterwards: cancel the key you pasted*: generate a new master key in Backblaze, then press *Done*. A new master
   key stops the previous one working; in an account made for ENLENS nothing else uses it.

If Backblaze's sign-up page keeps showing *Not so fast!* and the *I'm not a robot* box comes back each time you tick
it, its check does not work in that browser. Strict tracking protection, a privacy browser (Firefox at its strictest,
Brave, Zen, LibreWolf) or a VPN can cause this. Paste the address in another browser, such as Safari, Chrome or Edge,
and open *Application Keys* there too, where you are signed in.

### At Cloudflare

1. *Make a Cloudflare account*: paste `dash.cloudflare.com/sign-up` in your browser.
2. *Switch on R2 storage* (Cloudflare's storage service).
3. *Make a token and paste it here*: open the link *the token ENLENS needs*, choose *Create Token*, and paste the token.
   ENLENS makes a storage space in Cloudflare's EU area and tries it.

## Your institution's drive (SURFdrive, SURF Research Drive, a Nextcloud)

Most institutions' drives speak **WebDAV**, a standard way for programs to read and write files on a drive: SURFdrive
and SURF Research Drive for Dutch institutions, and a university's own Nextcloud or ownCloud. The team can then work in
a folder there. Nobody signs up anywhere, and the files stay at your institution. Everyone in the team needs an account
at **the same** drive.

### Setting up the drive folder

On the Team page, under *Start a team for this project*, the owner picks *Your institution's drive* and presses *Set up
in your institution's drive…*. The dialog has two steps, *Find your drive's WebDAV address* and *Make an app password
for ENLENS*, and asks for three things:

- **The drive's WebDAV address.** For SURFdrive, press *Use SURFdrive's address*
  (`https://surfdrive.surf.nl/files/remote.php/nonshib-webdav/`). A Nextcloud shows its address on its website, under
  *Files* → *Files settings* (bottom left); it looks like `https://<host>/remote.php/dav/files/<user>/`. SURF Research
  Drive shows its own. Type the address without your user name or password in it: ENLENS refuses an address that holds
  them.
- **Your user name at the drive**, as the drive's settings show it (on SURFdrive it is not always your e-mail address).
- **An app password**: in the drive's settings, under *Security*, make a new app password for ENLENS (SURFdrive calls
  it a *WebDAV password*). Never give ENLENS your main password. The app password stays in this computer's keychain
  (or, where there is none, in a file in ENLENS's folder that only you can read).

> [!WARNING]
> An app password opens **your whole account** at the drive, not only the team's folder. Make one for ENLENS alone, and
> remove it in the drive's settings when you stop working with ENLENS.

ENLENS checks the three, makes a folder named *ENLENS - <your project>* in your drive and tries it. To choose a name
not yet taken, it reads the names of the folders at the top of your drive (only their names). A colleague's ENLENS does
the same in their drive when they join, to find the shared folder.

**What the drive's administrators see:** the folder's name, which contains the project's name, and the accounts it is
shared with, as for any shared folder. The files in it are locked, so they cannot read your work. At Backblaze and
Cloudflare the names are random instead.

### Inviting and joining through the drive

For a drive, *Invite a colleague…* also asks for the colleague's **user name at the drive**. ENLENS then shares the
project's folder with them (they may read and change it, not share it further). Some drives do not let a program share
folders; then, or if you leave the user name empty, the dialog tells you to share the folder yourself on the drive's
website, allowing them to edit. The invite link carries no password. A second invite to the same user name (for a
colleague's second computer, or an invite made again) reuses the same share.

Where the drive says whose account a user name is, the dialog shows that name beside it (*shared with Carol de Vries
(cdevries)*). Check that it is your colleague: a user name typed one letter wrong can belong to someone else. If it is
not them, *Not them: withdraw the invite* stops sharing the folder with that account at once. Where the drive shows no
name, the dialog says so: check the account on the drive's website.

**Joining.** The colleague chooses *Join a team…* and pastes the link as usual. ENLENS sees that the team works in a
drive, shows the drive's full address, and asks for their own user name there and an app password they made for
ENLENS. The app password is sent only to that address. If ENLENS has not used that drive on their computer before (and
it is not one of SURF's), the dialog first asks them to confirm it is their institution's drive: they should compare
the address with the one their drive's settings show. A link that names one drive but points to another is refused.
ENLENS then finds the shared folder in their drive by itself (it may have another name there, or sit in a *Shared*
folder). If it cannot, it lists the folders at the top of their drive to choose from. If the folder is not there at
all, the owner has not shared it with them yet.

### Removing a colleague from the drive folder

When the owner removes a colleague, ENLENS stops sharing the folder with them where it can: when it shared the folder
itself, or when it knows their user name and the drive lets a program share. The removal dialog says beforehand which
case applies.

Where ENLENS cannot (the folder was shared on the website with an account it does not know, the drive has no sharing
interface, or the folder is in someone else's drive), the removal still goes ahead. The card *The storage space* then
keeps a note of what is left for you to do, until you choose *It is done* (or until ENLENS sees the share gone, where it
can look; it looks about once an hour). Until then the colleague can still read and write the folder, but the
project's key is replaced at once, so what is shared from then on is locked against them.

Removing the person whose drive holds the folder cannot stop it being shared with them: it is theirs. Move the team to
a folder in your own drive first (*Move to another storage space*). As at Cloudflare, a drive cannot keep each
colleague to their own part of the folder; ENLENS's signatures do that instead (a file written in someone else's name
is set aside).

### Looking after the folder

**Leave the folder to ENLENS.** It shows up in everyone's files, on the drive's website and in the drive's desktop
program, where deleting it is one click. Change nothing in it by hand, and leave it out of the folders the desktop
program keeps in step (in its settings, untick this one): ENLENS fetches what it needs itself. If files go missing
anyway, the owner's ENLENS writes the team's list of members and keys again at its next round, and each copy writes its
own files again within a day; the card *The storage space* then says that files were missing and were written again.
This works the same at Backblaze and Cloudflare.

**If you rename or move the folder** in your drive, ENLENS looks for it about every half hour by what it holds (the
team's list of members), at the top of your drive and in a *Shared* folder, and uses it again once found. Any deeper and
it is not found: put it back at the top, under any name.

**Replaced files take up space.** ENLENS replaces some of its files in the folder at each round. A Nextcloud (and SURF's
drives) keeps each replaced file in the trash bin, or as an older version, of the person whose drive holds the folder,
and that counts against their storage. The drive removes them by itself after a while (often 30 days). To make room
sooner, open the drive's website, choose *Deleted files* (bottom left in *Files*) and *Delete permanently*. Whether
replaced files are kept at all is up to the drive's administrators: ask your help desk if space runs short. ENLENS also
removes, once a day, hidden half-written files (named *.enlens-…*) that a cut-off connection can leave behind.

**When the drive refuses your app password** (because it was removed, or expired), ENLENS stops contacting the drive.
A drive that sees too many refused sign-ins from one address can slow them down or block them, also for your other
programs and for colleagues in the same building. The card *The storage space* says so until you make a new app
password in the drive's settings and enter it with *Enter a new app password…*. *Try the same one again* lets the next
round try once more. When the drive asks ENLENS to slow down, the round stops and the next one tries again.

**Handing the project over** (*Make owner…* on *Team* › *People and settings*) works as everywhere, but the folder
stays in the drive of the person who set it up. Only they can share it with new colleagues or stop sharing it, and the
dialogs say to ask them. To take full control, the new owner chooses *Move to another storage space* → *Your
institution's drive…*: ENLENS makes a folder in their own drive, shares it with the colleagues whose user names it
knows, and moves the team there.

> [!NOTE]
> Drive support has not been tried with a real drive yet. It was built and tested against a stand-in that follows the
> WebDAV standard and Nextcloud's documentation. In particular, nobody has yet seen how a real drive counts refused
> sign-ins, whether it gives the account's name when sharing, or how it names a folder with accents. If something does
> not work with your drive, *Team* › *Activity* says what the drive answered.

## Inviting a colleague

1. On *Team* › *People and settings*, the owner presses *Invite a colleague…* (under *People*, beside the invites not
   used yet; while the owner is alone in the space, *Activity* offers it on a card too). ENLENS makes a message with a
   link that starts with `enlens://join#`.
2. Send the message privately: the link holds the keys to your storage space.
3. The colleague opens ENLENS, chooses *Join a team…* in the project menu, and pastes the link. (*Join a team…* is
   also a button on the *Projects* page, and *Join with the invite link…* under *Invited to a team?* when ENLENS is
   first set up.) ENLENS makes a new project for the team.

A colleague who already has a copy of the team's project (one you sent them as a file earlier) can use *Join with an
invite link…* on that project's Team page instead. ENLENS asks where the team's project goes: *A new project* (marked
*Usual*) or *This project*.

Their first rounds bring in the documents and everything shared. Your ENLENS lets them in by itself at its next round,
and they then appear under *People*; until they have sent anything they are listed as *nothing sent yet*. A link works
once; *Withdraw* cancels one not used yet.

**One project per space on a computer.** A computer works in a space through one project only. A link for a space that
another project on the same computer already works in (your own invite link, tried on your own computer, say) is
refused, and ENLENS names the project to open instead. If two projects on one computer work in the same space anyway
(from an older ENLENS, or a project folder duplicated by hand), only the one that last connected goes on. The Team page
of the other says to choose *Stop using the storage space here* in the one you do not use. If the second project's join
replaced the first one's keys, the first also says to stop and join again with a new invite link (or, as the owner, to
set up a new storage space and invite your colleagues again).

## On the Team page

The Team page has two views, shown as tabs under its title. *Activity* holds the day-to-day work (what waits for your
word, *Sync now*, what came in). *People and settings* is where the team itself is managed: the card *The storage
space* says where the space is and lists the invites not used yet, and *People* lists everyone in it.

**The space's keys.** The owner's copy keeps the keys that let it invite and remove people (*keeps the space's keys*).
When the project's owner changes, the keys move to the new owner's copy by themselves, at the old owner's next round
once the new owner is in the space. Until then the old owner's copy still keeps them and says so under *People*, but
acts as a Member: it no longer invites, withdraws invites, removes anyone or moves the team. If the new owner is not in
the space yet, the old owner's *People* offers *Make an invite for …*, an invite only the new owner can use; once they
have joined with it, the keys go to their copy and the old owner's computer keeps none. The storage account itself
remains the person's who made it, who can always reach the space through the company's website. For a complete
hand-over, the new owner moves the team to a storage space of their own (below).

The owner can also:

- **Remove** a colleague: *More* on their row under *People* → *Remove from the team…*. Their keys stop working, and the
  project's key is replaced for everyone else, so what is written afterwards does not open for them. What they shared
  before stays in the project.
- **Move to another storage space** (a fold on the card *The storage space*), when the space is lost, unpaid or should
  change. Set up a new one: every copy writes what it shares there again, and your colleagues' copies follow by
  themselves. If the old space can no longer be reached, send them new invites. When you move to your institution's
  drive, colleagues who already work in a drive at the same address follow with their own account once the new folder
  is shared with them (ENLENS shares it with the user names you gave at their invites). Colleagues coming from
  Backblaze, Cloudflare or another drive cannot follow by themselves, because ENLENS knows no account of theirs there:
  their Team page asks them for a new invite, and yours lists their names.

A file in the space that was not signed by the member whose part it is in (someone wrote in another person's name) is
*set aside*: it never comes into your project, and the card says so (more under *Technical details*).

**Stop using the storage space here** (the last card of *People and settings*) stops this copy and forgets its keys;
nothing in the space is removed. To come back, ask the owner for a new invite.

## Your other account: your private work on both computers

If you use two computers, each is an account of its own in the team ([A second computer is a second
person](roles.md#a-second-computer-is-a-second-person)), and the owner can mark both as you (*More* › *Same person
as…*). Your shared work is on both computers anyway. Your **private** work (checks, sets of themes, codebooks, notes,
research log entries and links between terms you have not shared) can be on both too, through the storage space:

1. On one computer, open *Team* › *People and settings*. The card **Your other account** lists the account the owner
   marked as you, with when it joined the team and a **check code** (three groups of four letters and digits). Press
   **Send my private work…**. The dialog shows the check code again.
2. On the other computer, do the same. Compare the check codes first: they match only when each computer sees the
   other's real account. A different code means it is not your other account: do not turn it on.
3. From the next rounds, your private work goes both ways. The row says *your private work goes both ways*, with when
   work was last sent and received.

Nothing goes before **both** accounts have turned it on, each on its own computer: the owner's mark alone sends
nothing. What arrives stays private on the other computer too, marked as made by you, and is never sent to colleagues.

- **Sharing from either computer.** *Share* on the computer that did not make an item asks the computer that made it,
  which shares it at its next round, so your colleagues see it shared by you, its maker. *Unshare* stops it going from
  there at once and asks the other computer to take it back too.
- **Editing.** You can edit your notes and research log entries from either computer. When both computers changed the
  same check, both versions are kept, as in a [sync clash](together.md#a-sync-clash).
- **Removing.** Removing a check, a set of themes, a note or an entry removes it on the other computer too, unless it
  changed there meanwhile. A codebook or a link between terms you remove stays on the other computer until you remove
  it there.

**Stop…** on the row ends it, from either computer, at any time; what already arrived stays on both. It also ends by
itself when either account leaves or is removed from the team, or when the owner no longer marks both as you; the row
then says why. With a plain shared folder it is not offered: the card says it needs a storage space. If the card says
*The team's list of members gives this account other keys than this computer's own*, nothing is sent or taken in. Tell
the owner (their copy signs that list); you may need a new invite.

How your two copies come together follows the same rules as with a colleague: [How two copies of a project come
together](how-two-copies-come-together.md).
