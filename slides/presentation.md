---
marp: true
theme: dark
paginate: true
footer: '[↑ Contents](#1)'
---

<!-- _class: lead toc -->
<!-- _footer: '' -->
<!-- _paginate: false -->

# GNOME Shell Internals
### Architecture on Fedora and RHEL

1. [Overview](#2)
2. [X11 vs. Wayland](#7)
3. [Boot to login](#17)
4. [D-Bus and PolicyKit](#26)
5. [GNOME Shell and Mutter](#36)
6. [Anatomy of a window](#44)
7. [Identity, registration and access](#54)
8. [Supporting services](#67)
9. [Putting it together](#73)
10. [Hands-on: commands](#78)
11. [Bonus: Plymouth](#90)

---

<!-- _class: divider -->

# 1. Overview
### The layers from firmware to apps

---

# What a desktop is on Fedora/RHEL

- Display server: owns the screen and the input devices
- Compositor: combines all windows into one picture
- Window manager: places, moves and stacks the windows
- Shell: the user interface around the windows
- Toolkit: the widgets apps are built from (GTK, Qt)
- On Wayland, the first three are one program: Mutter

<!--
Before looking at the parts, agree on the words, because they are used loosely. A display server owns the screen and the input devices. A compositor takes the pictures each application draws and combines them into the final frame. A window manager decides where windows go and how they stack. A shell is the surrounding interface: top bar, Overview, notifications. A toolkit such as GTK provides the buttons and text boxes an application is built from. Under X11 these were separate programs. Under Wayland on GNOME, the display server, compositor and window manager are all Mutter, and the Shell runs inside it.
-->

---

# The full stack at a glance

![bg right:42% fit](../images/generated/stack.svg)

- Firmware, bootloader and the Linux kernel come first
- systemd starts the system services
- GDM shows the login screen
- gnome-session builds your user session
- GNOME Shell and Mutter put the desktop on screen
- Applications run on top of all of it

<!--
Read it from the bottom up: each arrow means "starts". The firmware loads the kernel, the kernel boots systemd, systemd starts GDM, GDM starts a user session, the session starts GNOME Shell, and the Shell launches your apps. The Shell and Mutter box is highlighted because it is the subject of this talk; everything below it is what it stands on. Later sections take each layer in turn.
-->

---

# Fedora, RHEL and clones

- Fedora: the upstream; a new GNOME about every six months
- Fedora 45 ships GNOME 51
- RHEL: a major release roughly every three years
- Each major release keeps one GNOME version
- RHEL 9 ships GNOME 40; RHEL 10 ships GNOME 47
- AlmaLinux and Rocky rebuild RHEL, so the desktop matches
- Check yours with `gnome-shell --version`

<!--
Fedora moves quickly and is where new desktop features appear first. RHEL takes a snapshot for each major release and then keeps that GNOME version stable for years, with fixes backported, which is why the same talk has to name versions. AlmaLinux and Rocky are rebuilds of the RHEL source, so what is said about RHEL applies to them. Fedora 45 is the demo machine used in this deck; please confirm the RHEL GNOME versions against the release notes for the minor release you run.
-->

---

# Follow one window through the stack

- A GTK4 app asks for a window: [Anatomy of a window](#44)
- Mutter places it and draws the frame: [Shell and Mutter](#36)
- Kernel DRM/KMS puts it on the screen: [X11 vs. Wayland](#7)
- Who the app is and what it may do: [Identity and access](#54)
- How you got here: [Boot to login](#17)
- How privileged requests are approved: [D-Bus and PolicyKit](#26)

<!--
This deck uses one running example: a small GTK4 application that opens a window. Every component we meet shows up as a step on that window's path. You can read it in order, or use these links to jump to the part you care about. The example program itself is in section 6.
-->

---

<!-- _class: divider -->

# 2. X11 vs. Wayland
### Why the old model had to go

---

# How X11 worked

![bg right:42% fit](../images/generated/x11-model.svg)

- One X server owns the display and the input
- Everything else is a client, even the window manager
- Clients draw through the server
- Compositing was added later, as one more client
- Access control: an XAuthority cookie, or `xhost`
- Any client with access sees everything
- Clients could run on another machine

<!--
X11 dates from the 1980s. The design puts one server at the centre. Applications, the window manager and later the compositor are all clients of that server. That was flexible, and it allowed programs to run across the network. But it also means the server sits in the middle of every drawing and input operation, and anything that is allowed to connect can see and do everything on that display.
-->

---

# Why X11 aged out

- Any client can read pixels and fake input
- Compositing was bolted on, with extra copies and tearing
- The server in the middle adds latency
- One scale for every screen: poor mixed-DPI support
- Modern apps draw themselves; X core drawing goes unused
- Decades of extensions are hard to change safely
- Development moved on; Xwayland is what is maintained

<!--
None of these is a single fatal flaw; together they made X11 a poor base for a modern desktop. The security model is the clearest one: there is no isolation between clients. Compositing, high-DPI screens and smooth frame delivery all had to be fitted around a design from before they existed. Applications now render themselves with the GPU and just hand over pixels, so most of what the X server was built to do is no longer used. The X.Org server itself is in maintenance mode, and the active work is in Xwayland.
-->

---

# Why Motif and CDE are gone

- Motif: a toolkit from the Open Software Foundation, about 1990
- Built on Xt and Xlib, so it needs X11
- CDE: the Unix vendors' desktop, built on Motif
- Both were proprietary until 2012
- GTK and Qt were free, and the vendors moved to them
- No Wayland port, so no path forward
- Old Motif programs still run through XWayland

<!--
Motif and the Common Desktop Environment came from the commercial Unix era, shipped by vendors such as HP, IBM and Sun. They were closed source for most of their life and were released under the LGPL only in 2012, by which time GTK and Qt had taken over and the vendors had moved to GNOME and KDE. Because Motif is built directly on the X libraries, it has no Wayland backend. The dates here are from memory, so please check them before presenting.
-->

---

# The Wayland model

![bg right:42% fit](../images/generated/wayland-model.svg)

- The compositor is the display server
- Clients render into their own buffers
- They hand the buffers over and receive events
- A small core protocol, plus extensions like `xdg-shell`
- Clients are isolated from each other by design
- No network transparency: use RDP or PipeWire instead

<!--
Wayland removes the middle layer. The compositor is the display server, so there is one program deciding what appears on screen and which window gets each input event. Applications render into their own buffers, using the GPU or the CPU, and tell the compositor when a new frame is ready. The core protocol is deliberately small, and features such as windows, popups and screen capture are added as extensions. Remote access is no longer built in; it is provided separately, for example by RDP.
-->

---

# Kernel plumbing

![bg right:42% fit](../images/generated/kernel-plumbing.svg)

- DRM/KMS: GPU access and display modes, in `/dev/dri`
- GBM and EGL: allocate buffers and render
- dmabuf: share GPU buffers without copying
- evdev and libinput: raw events become pointers and gestures
- logind hands the device files to the compositor
- So the compositor does not run as root

<!--
This is what Mutter stands on. The kernel's DRM and KMS drivers provide access to the GPU and set display modes. GBM and EGL let the compositor allocate buffers and render into them, and dmabuf lets clients share GPU buffers with it without copying. For input, the kernel exposes events through evdev, and libinput turns them into pointer motion and gestures. The compositor gets its device files from systemd-logind, which is why it can run as a normal user.
-->

---

# Many devices in, one seat out

![w:1100](../images/generated/input-funnel.svg)

<!--
This explains why every mouse and keyboard looks like the same device to an application. The kernel and libinput do keep a full list: each physical device is its own entry, and you can see them with libinput list-devices. Mutter then merges them. It presents one logical seat to applications, called a wl_seat, and that seat has at most one pointer, one keyboard and one touch interface. So the decision is made in two places: in the Wayland protocol, where the seat interface is defined as one pointer, one keyboard and one touch, and in Mutter, which exposes a single seat and hides the list. Applications do not get to enumerate devices or learn which physical device an event came from. The reasons are privacy, because device lists make a good fingerprint, simplicity, and keeping device policy such as acceleration and button mapping in one place, the compositor. Two clarifications. First, X11 was not so different by default: the core protocol also merged everything into a virtual core pointer and keyboard. The difference is that X11's XInput2 extension let clients list the devices and even create several independent pointers, and Wayland has no equivalent. Second, do not confuse the two meanings of seat. A logind seat is a group of hardware for one workstation. A Wayland wl_seat is one logical set of input focus inside the compositor.
-->

---

# One pointer, one keyboard

- Wayland defines a seat: one pointer, one keyboard, one touch
- Mutter exposes a single `wl_seat` to every app
- The device list stops at libinput; apps never see it
- The protocol has no call to list devices or pick one
- X11 merged devices too; XInput2 could list them
- A logind seat and a `wl_seat` are different things
- Tablets and gamepads use other paths

<!--
The slide before showed the funnel; this one puts the claims in words. Tablets use a separate tablet protocol, and game controllers are read straight from the kernel by the application or a library such as SDL, not through Wayland. Per-device settings, such as touchpad speed, are configured through the compositor's settings, not by applications.
-->

---

# XWayland for legacy apps

![bg right:42% fit](../images/generated/xwayland.svg)

- An X server that is itself a Wayland client
- Started on demand by Mutter
- Mutter is the window manager for its X11 windows
- X11 apps see a normal X display
- X11 apps cannot see Wayland windows
- Tools like `xdotool` reach only X11 windows
- Scaled displays can blur X11 apps

<!--
Xwayland lets old applications keep working. It is a normal X server, but instead of owning the display it draws into windows that Mutter shows, so it is just another Wayland client. Mutter starts it when the first X11 program asks for it. The two worlds stay separate: X11 programs cannot capture or control Wayland windows, which is why some automation and screen-capture tools behave differently. X11 applications can also look soft on a scaled display.
-->

---

# Status on RHEL

- RHEL 8: Wayland by default, Xorg session available
- RHEL 9: Wayland by default, Xorg session still available
- RHEL 10: Wayland only; the Xorg server is gone
- Xwayland stays, so X11 apps still run
- Fedora 45: no Xorg server, no X11 session
- Remote desktop uses RDP (GNOME Remote Desktop)

<!--
The Xorg situation depends on the release. Fedora 45 has no Xorg server and no X11 session; the test machine confirms it. RHEL 10 removed the Xorg server and keeps only Xwayland. RHEL 9 still offers an Xorg session as an alternative, and RHEL 8 defaults to Wayland with Xorg available. Please confirm these against the release notes for the exact minor release; there were also exceptions for some graphics drivers on older releases.
-->

---

<!-- _class: divider -->

# 3. Boot to login
### From power-on to a session

---

# systemd and the graphical target

- Firmware, bootloader, kernel, then the initramfs
- Plymouth shows the boot splash ([see bonus](#90))
- systemd starts; the default target is `graphical.target`
- That target pulls in the display manager, GDM
- `gdm.service` takes over tty1 from the text login
- It waits for `systemd-user-sessions.service`
- `Restart=always`: if GDM dies, it comes back
- Check: `systemctl get-default`

<!--
Everything graphical starts from the default target. On Fedora and RHEL desktops it is graphical.target, which pulls in the display manager service. The GDM unit declares a conflict with the text login on the first virtual terminal, so GDM takes that terminal over. It starts after the user sessions are allowed, and it is set to restart if it ever crashes, so a failed login screen comes back by itself.
-->

---

# GDM and the greeter

- `gdm.service` runs the GDM daemon as root
- It starts a greeter session as the `gdm` user
- The greeter is GNOME Shell in login-screen mode
- Its PAM service is `gdm-launch-environment`
- GDM talks to it over D-Bus: `org.gnome.DisplayManager`
- Handles autologin, fingerprint and smartcard login
- After login the greeter exits; your session starts

<!--
The login screen is not a separate program. It is a copy of GNOME Shell running as the unprivileged gdm user in a special mode. GDM, running as root, starts it and talks to it over D-Bus. The greeter does not check passwords itself; it hands the answer to GDM, which uses PAM. On the test machine the greeter runs on the first virtual terminal and your own session starts on a new one, usually the second.
-->

---

# PAM

- Pluggable Authentication Modules, configured per service
- Four stacks: auth, account, password, session
- Each line is a control flag, a module and arguments
- `required`, `requisite`, `sufficient`, `optional` decide how failures count
- `authselect` builds `system-auth` and `password-auth`
- `pam_sss` serves SSSD users; `pam_selinux`, `pam_nologin`, `pam_systemd` and more
- Fingerprint and smartcard have their own GDM services

<!--
PAM separates the programs that need to know who you are from the way that is checked. Each service has a file that lists modules in four stacks: one to authenticate, one to check the account is allowed, one for password changes and one that runs when a session opens or closes. The flags say whether a module failing ends the login. On RHEL the shared files are generated by authselect from a profile such as local or sssd, so changes should be made through authselect rather than by editing them.
-->

---

# PAM in GDM

```
# gdm-password (trimmed)
auth     substack  gdm-password-auth-substack
-auth    optional  pam_gnome_keyring.so
account  required  pam_nologin.so
account  include   password-auth
session  required  pam_loginuid.so
session  include   password-auth
-session optional  pam_gnome_keyring.so auto_start
```

- One PAM service per login method
- The keyring unlocks with the same password
- `/etc/pam.d` on RHEL; `/usr/lib/pam.d` on Fedora 45

<!--
This is a trimmed copy of the real GDM password service. The substack does the actual authentication, the keyring modules unlock your stored passwords with the password you just typed, pam_loginuid records who you are for auditing, and the session lines pull in the shared stack, which is where pam_systemd registers the login. Other methods have their own files, such as gdm-fingerprint, gdm-smartcard and gdm-autologin, and gdm-launch-environment is used to start the greeter itself. Fedora 45 keeps vendor files under /usr/lib/pam.d; RHEL uses /etc/pam.d, so please check which your release uses.
-->

---

# systemd-logind

- Tracks users, sessions and seats
- `pam_systemd` asks logind to create the session at login
- Creates `XDG_RUNTIME_DIR`, `/run/user/<uid>`
- Starts `user@<uid>.service`, your own `systemd --user`
- A seat is a group of devices that belong together: `seat0`
- `TakeDevice` hands the GPU and input files to the compositor
- Also handles VT switching, suspend and inhibitors

<!--
logind is the registry of who is logged in and where. At login, the PAM session stack calls it, and it creates a session, the user's runtime directory and the per-user systemd manager. For graphical use its most important job is device access: it hands the compositor the GPU and input device files, and takes them away again when you switch to another session. That is why the Shell does not need to be root. The XDG in the runtime directory name stands for X Desktop Group, a legacy name explained in section 7.
-->

---

# Seats and sessions

![bg right:44% fit](../images/generated/seat-session.svg)

- Seat: devices that belong together
- `seat0`: the screen and keyboard you sit at
- Session: one login by one user
- Many sessions share a seat; one is active
- The active session owns the devices
- `ssh` sessions have no seat
- Not the same as Wayland's `wl_seat` (section 2)

<!--
A seat is hardware: the set of devices that are physically together, such as the monitor, the GPU, the keyboard and the mouse. On a normal PC there is one, called seat0. A session is not hardware. It is one login by one user: a graphical login, a text console, or a remote ssh connection. The two are kept separate because they are not one to one. Several people can be logged in on the same machine, so several sessions share one seat, but there is only one screen and keyboard, so only one of them can be active at a time. logind gives the active session the devices and takes them away from the others, which is what makes fast user switching and switching to a text console work. Some sessions have no seat at all: an ssh login has no screen or keyboard to own. Special cases also have a class: the login screen is a session of class greeter, and your own systemd --user is shown with class manager. Machines with several independent sets of screens and keyboards can define extra seats, but that is rare.
-->

---

# Starting the user session

- GDM runs the session named in `/usr/share/wayland-sessions`
- `gnome.desktop` has `Exec=gnome-session`
- `gnome.session` lists the required components
- Recent releases use systemd targets, `gnome-session@gnome.target`
- The session D-Bus bus is up first
- The Shell and the helper services follow
- `loginctl`: `Type=wayland` confirms it

<!--
The choice you make on the login screen is just a desktop file in the Wayland sessions directory. Its Exec line starts gnome-session, which reads the session definition and brings up the components. On recent releases the session is organised with systemd user targets, so the components are ordinary user services. The user's D-Bus session bus is available first, because nearly everything else uses it. On Fedora 45 there is no X11 sessions directory content at all, so Wayland is the only choice.
-->

---

<!-- _class: diagram -->

# Login sequence

![h:540](../images/generated/login.svg)

<!--
This pulls the section together. GDM collects the credentials and asks PAM to authenticate the user. On success it asks PAM to open a session, and the session stack calls logind through pam_systemd. logind creates the session and the runtime directory and starts the user's systemd manager. GDM then starts gnome-session as the user, and the Shell asks logind for the GPU and input devices. When it has them, the first frame can be drawn.
-->

---

<!-- _class: divider -->

# 4. D-Bus and PolicyKit
### The message bus and privilege

---

# D-Bus basics

![bg right:42% fit](../images/generated/dbus-buses.svg)

- Two buses: system (one per machine), session (one per login)
- Session bus: `$XDG_RUNTIME_DIR/bus`
- Message types: method call, reply, error, signal
- Services own names; objects have paths and interfaces
- Names like `org.freedesktop.login1`
- `dbus-broker` is the bus implementation here

<!--
D-Bus is how desktop components talk to each other. There are two buses. The system bus is shared by the machine and carries system services such as logind and NetworkManager. Each login also gets its own session bus, with the Shell, the portals and the settings service. A message is a method call with a reply, an error, or a signal broadcast. Services claim names, and expose objects with interfaces. Fedora uses dbus-broker as the implementation, and recent RHEL releases do as well, but please check.
-->

---

# Activation and policy

- A service can be started the first time its name is used
- Session: `/usr/share/dbus-1/services/*.service`
- System: `/usr/share/dbus-1/system-services/*.service`
- Policy decides who may own names and send messages
- System bus policy: `/usr/share/dbus-1/system.d/*.conf`
- The session bus has no policy by default
- Sandboxes filter it with `xdg-dbus-proxy`

<!--
Services do not have to run all the time. The activation files tell the bus which program to start when a name is used for the first time, and on systemd systems they usually hand the job to a unit. The system bus is protected by policy files that say which users may own a name or call a method. The session bus has no such policy, since everything on it is already your own user; sandboxes put a filtering proxy in front of it instead.
-->

---

# Services on the bus

- System bus: `org.freedesktop.login1` (logind)
- `org.freedesktop.PolicyKit1` (polkit)
- `org.freedesktop.NetworkManager`
- `org.gnome.DisplayManager` (GDM)
- Session bus: `org.gnome.Shell`
- `org.freedesktop.portal.Desktop`
- `ca.desrt.dconf` (settings)

<!--
These are the names you will meet most often. On the system bus, logind, polkit, NetworkManager and GDM; many more, such as firewalld and tuned, appear on a typical machine. On the session bus, the Shell, the portal service and dconf. The commands section shows how to list them yourself with busctl.
-->

---

# Two channels: Wayland and D-Bus

![w:1100](../images/generated/two-channels.svg)

<!--
This is the distinction that causes the most confusion, so here it is side by side. An application has two ways to reach the desktop. The first is the Wayland socket, a direct connection to Mutter. It is used for everything about the application's own windows: creating them, sending the pixels, receiving keyboard and mouse events, copy and paste. It is fast, it carries buffers and file descriptors, and it is tied to individual windows. The second is D-Bus, which is a general message bus. It is used when the application wants a service to do something for it: show a notification, take a screenshot, open a file chooser, read a setting, or ask a system service to do something privileged. Mutter and the Shell take part in both: they are the Wayland server, and they also own names on the session bus. The rule of thumb is that Wayland is for my window, and D-Bus is for asking someone else to do something.
-->

---

# Which channel for what?

| The application wants to … | Channel |
|---|---|
| Open a window, set its title | Wayland |
| Send pixels, receive keys and mouse | Wayland |
| Copy and paste | Wayland |
| Show a notification | D-Bus: the Shell |
| Screenshot or share the screen | D-Bus: portal, then PipeWire |
| Pick a file | D-Bus: portal |
| Read a setting | D-Bus: dconf |
| Reboot, change the network | D-Bus: system bus, then polkit |

<!--
Use this as a quick test. Anything that is about the application's own window and its input goes over the Wayland socket. Anything that asks another program to act goes over D-Bus, on the session bus for desktop services and on the system bus for machine-wide ones. Screen sharing uses both worlds: the request goes over D-Bus to a portal, and the video then flows as a PipeWire stream. The reasons for the split: Wayland is a fast, window-centred protocol that can pass buffers, while D-Bus has names, policy and activation, which suit services and permissions.
-->

---

# PolicyKit

- Decides whether a caller may do a privileged action
- The service asks polkit; the caller never does
- Actions: `/usr/share/polkit-1/actions/*.policy`
- Each action has defaults for any, inactive and active sessions
- Answers: `yes`, `no`, `auth_self`, `auth_admin`, and `_keep` forms
- Rules in JavaScript can override the defaults
- Runs as `polkitd` on the system bus
- System-wide only: `systemctl --user` never asks polkit

<!--
Many system services run as root and must decide whether the user who called them is allowed. Rather than every service inventing its own rules, they ask polkit. The question is: may this caller do this action? Each action is defined in a policy file with default answers depending on whether the caller is on an active local session, an inactive one or remote. Administrators can then override the defaults with rules, without changing the service. Polkit is system-wide: there is one daemon on the system bus and one set of rule directories, with no per-user rules. Commands such as systemctl --user talk to your own systemd manager, which runs as you, so there is no privilege boundary and polkit is never asked. Administrators control user space with other tools: dconf locks, drop-ins in /etc/systemd/user, Flatpak overrides and SELinux.
-->

---

# Polkit rules

```
// /etc/polkit-1/rules.d/50-reboot.rules
polkit.addRule(function(action, subject) {
    if (action.id == "org.freedesktop.login1.reboot" &&
        subject.isInGroup("wheel")) {
        return polkit.Result.YES;
    }
});
```

- Files in `rules.d`, handled in name order
- The first rule that returns an answer wins
- Returning nothing means no opinion: defaults apply
- A catch-all `NO` would override those defaults
- Add yours in `/etc/polkit-1/rules.d`

<!--
A rule is a small JavaScript function. It gets the action being asked about and the subject asking, and may return an answer. If it returns nothing, the next rule is tried, and finally the defaults from the policy file. The example lets members of the wheel group reboot without a prompt. Rule files in both the shipped and the local directory are read in alphabetical order, so the number prefix controls precedence. The example deliberately has no default answer. A rule that returns nothing, or polkit.Result.NOT_HANDLED, expresses no opinion, so polkit tries the next rule and finally the defaults in the action's policy file. A catch-all NO would override those defaults for everyone and stop later rule files being consulted. Use an explicit NO only to lock down one specific action, inside the if for that action.
-->

---

# The polkit agent in the Shell

- If the answer needs authentication, polkit finds an agent
- GNOME Shell is the agent for your session
- It shows the password dialog
- A setuid helper checks the password with PAM
- PAM service `polkit-1`, which includes `system-auth`
- The result goes back to polkit
- `_keep` answers are remembered for a short time

<!--
When a rule or default says that authentication is required, polkitd looks for an authentication agent registered for the caller's session. In GNOME the Shell itself is that agent, which is why the password prompt looks like part of the desktop. The Shell collects the password and passes it to a small privileged helper, which verifies it through the polkit-1 PAM service. This reuses the same PAM stacks as the login. The Shell draws other trusted prompts in the same way, such as the keyring unlock dialog, which it serves under the name org.gnome.keyring.SystemPrompter. Terminal programs such as pkexec use a text agent instead.
-->

---

<!-- _class: diagram -->

# Privilege flow

![h:540](../images/generated/polkit.svg)

<!--
Follow one privileged request from top to bottom. The application calls a service over D-Bus, here logind. The service does not decide: it asks polkitd whether this caller may do the action. If a password is needed, polkitd asks the agent, which is the Shell, to authenticate the user. PAM checks the password, success goes back, polkitd answers the service, and the service, which runs as root, does the work. The application only gets a reply saying the request was accepted. The application never holds any privilege itself, and knowing the command does not help it: reboot and systemctl reboot are just D-Bus clients that send this same request, and the raw reboot system call needs a capability that ordinary processes do not have.
-->

---

<!-- _class: divider -->

# 5. GNOME Shell and Mutter
### Compositor, window manager and UI

---

<!-- _class: diagram -->

# Shell architecture

![h:540](../images/generated/shell-architecture.svg)

<!--
Read the diagram from the outside in.

Top left are the clients. Native Wayland apps, such as GTK4 or Qt programs, talk the Wayland protocol straight to the compositor. Older X11 apps go through XWayland, a rootless X server that is itself just another Wayland client; it translates between the two worlds, so legacy apps still work without the desktop running a real X server.

The purple box is the centre of the talk: the gnome-shell process. Three things live inside this single process. Mutter is the core: it is the Wayland display server, the window manager and the compositor, and it builds on Clutter and Cogl for the scene graph and OpenGL drawing. The Shell UI, written in JavaScript with the St widget toolkit, plugs into Mutter as a plugin. It draws the top bar, the Overview and the notifications. Extensions are JavaScript that loads into the same process and can change or extend the Shell UI.

At the bottom is what Mutter depends on. It sends finished frames to the kernel's DRM/KMS layer with a page flip, reads keyboard, mouse and touch events from libinput, and asks systemd-logind to open the GPU and input devices on its behalf, so the compositor does not need to run as root.

The solid lines from the clients are the Wayland socket, which carries windows, pixels and input. The dashed line is D-Bus, used when an app asks the Shell or another service to do something, such as a notification or a screenshot; section 4 explains when each is used.

The point to take away: in X11 the X server, window manager and panel were separate programs. Here they are one process. That makes the design simpler and faster, but it also means a crashing extension or a Shell bug can end the whole session. The sections that follow take each box in turn.
-->

---

# Mutter

![bg right:40% fit](../images/generated/map-mutter.svg)

- Window manager and compositor in one
- Is the Wayland display server
- Also manages X11 windows via XWayland
- Built on Clutter (scene graph) and Cogl (GL)
- Talks to the kernel through KMS and libinput
- Shipped as a library, libmutter

<!--
The map on the right shows where Mutter sits: inside the gnome-shell process, between the Shell UI above and the rendering and kernel layers below. The frame pipeline has its own slide.
-->

---

# GNOME Shell

![bg right:40% fit](../images/generated/map-shell.svg)

- The desktop UI: top bar, Overview, notifications, lock screen
- Written in JavaScript (GJS, GNOME's JavaScript engine)
- St, the Shell Toolkit: the Shell's own widgets
- St draws with Clutter and is styled with CSS
- Reaches Mutter through GObject introspection
- Runs as a Mutter plugin, in the same process
- Themed with CSS: `gnome-shell.css`

<!--
The Shell is the part you see: the top bar, the Overview, notifications and the lock screen. Most of it is JavaScript. GJS is GNOME's JavaScript binding, which runs the code on Mozilla's SpiderMonkey engine. St stands for Shell Toolkit. It is a small widget library, written in C, that provides the buttons, labels, boxes and scroll views the Shell is built from. It draws using Clutter and is styled with CSS, which is why a Shell theme is a CSS file. It is separate from GTK, the toolkit applications use, and it exists only for the Shell's own interface. The JavaScript reaches St, Clutter and Mutter through GObject introspection, which exposes C libraries to other languages without hand-written glue. I believe St descends from an earlier toolkit used in Moblin, but please check before saying so.
-->

---

# Frame pipeline

![bg right:42% fit](../images/generated/frame-pipeline.svg)

1. Client commits a buffer (dmabuf or shm)
2. Mutter imports it as a texture in the scene
3. Shell UI and windows are painted on one Clutter stage
4. Cogl composites the frame with OpenGL
5. KMS page-flips on vblank
6. Fullscreen clients can bypass step 4: direct scanout

<!-- Pacing: the frame clock drives painting; clients get frame callbacks to match. -->

---

# Input path

![bg right:40% fit](../images/generated/map-input.svg)

- Kernel evdev, read by libinput
- Mutter's native backend receives every event first
- The Shell gets first look: shortcuts, Overview, grabs
- Then Mutter routes to the focused surface via `wl_seat`
- Clients never see events meant for other windows

---

# Extensions

![bg right:40% fit](../images/generated/map-extensions.svg)

- JavaScript modules loaded into the gnome-shell process
- Each has `metadata.json` (uuid, supported shell-versions) and `extension.js`
- Lifecycle: `enable()` and `disable()`
- User extensions: `~/.local/share/gnome-shell/extensions`
- System extensions: `/usr/share/gnome-shell/extensions`
- On RHEL, a few ship as optional `gnome-shell-extension-*` packages

---

# Extension risks

![bg right:38% fit](../images/generated/map-extensions.svg)

- No sandbox: runs inside the compositor, as you
- Sees every window and every keystroke
- X11 gave every client this power; here only installed code has it
- Unsandboxed apps running as you can install one
- A bug can crash the compositor, and the session
- GNOME upgrades often break extensions
- Admins can lock them down with dconf

<!--
Be precise about the comparison with X11. An extension runs inside the compositor, so it can see every window and every keystroke, inject input, read the user's files and start programs. That is the same power X11 gave to every client on the display. The difference is who gets it. Under X11 any program that could connect had it by default. Under Wayland ordinary applications are isolated, and only code that is installed into the Shell itself has this access, which is a much smaller set that the user chooses. There is an important caveat. A process that is already running as your user and is not sandboxed can write an extension into your extensions directory and enable it through the org.gnome.shell GSettings keys, so Wayland isolation mainly protects you from sandboxed or otherwise restricted applications. That is the reason the sandboxing and portal slides matter. The usual safeguard is the review at extensions.gnome.org. Administrators can lock down extensions with dconf, for example by locking the enabled-extensions key or turning off user extensions; please verify the exact key names for your release before quoting them. Version mismatches are also blocked by a version check, which is why extensions often stop working after a GNOME upgrade.
-->

---

<!-- _class: divider -->

# 6. Anatomy of a window
### A GTK4 app opens a window

---

# The program

```python
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

def on_activate(app):
    win = Gtk.ApplicationWindow(application=app, title="Hello")
    win.set_default_size(400, 300)
    win.present()

app = Gtk.Application(application_id="org.example.Hello")
app.connect("activate", on_activate)
app.run(None)
```

<!--
This is our running example: about ten lines that open one window. Notice what the code can ask for: a title, a default size, and present(). There is no call to say where on the screen the window goes. The rest of this section explains why.
-->

---

# From app to display

![bg right:42% fit](../images/generated/app-to-display.svg)

- `Gtk.Application` registers the app ID on the D-Bus session bus
- GDK picks the Wayland backend; X11 is only a fallback
- It connects to the compositor's socket in `$XDG_RUNTIME_DIR`
- GSK renders the widgets into buffers
- Mutter is on the other end of the socket

<!--
When the program starts, GApplication claims the application ID on the session bus, which gives single-instance behaviour. GDK then checks the environment: if WAYLAND_DISPLAY is set it uses the Wayland backend, otherwise it falls back to X11. The Wayland connection is a Unix socket in the user's runtime directory. GTK's renderer, GSK, draws the widgets with OpenGL or Vulkan into buffers that are handed to Mutter.
-->

---

# Protocol handshake

- The client asks the registry for what the compositor offers
- It binds the globals it needs: `wl_compositor`, `xdg_wm_base`, `wl_seat`
- `wl_surface` is a plain rectangle of pixels
- `xdg_surface` and `xdg_toplevel` turn it into a window
- Title and `app_id` identify the window to the Shell
- `app_id` links the window to its `.desktop` file and icon

<!--
Wayland starts with a discovery step: the compositor advertises interfaces called globals, and the client binds the ones it needs. A bare wl_surface is only pixels. The xdg-shell protocol wraps it as an xdg_surface and gives it the role of a toplevel window. The client then sets a title and an app_id. The Shell uses the app_id to find the matching .desktop file, which is how the window gets its icon and its place in the Dash.
-->

---

<!-- _class: diagram -->

# Configure, acknowledge, commit

![h:540](../images/generated/handshake.svg)

<!--
Follow the arrows top to bottom. The client builds the window and commits it without a buffer; at this point nothing is visible. Mutter answers with a configure event carrying the size and states, and a serial number. The client acknowledges that serial, renders its first frame at the size it was given, attaches the buffer and commits. Only then is the window mapped. Note the highlighted box: the compositor decides size and position here, and only the size is passed back to the client.
-->

---

# Frame and input path

- Pixels go out: buffer, scene, KMS (see section 5)
- Input comes in: libinput, Mutter, focused surface
- Frame callbacks tell the client when to draw again
- Clients only get events for their own surfaces
- No client sees what another window displays or receives

<!--
This is the section 5 pipeline seen from the application's side. The client never talks to the hardware. It hands over buffers and receives input events only for surfaces it owns. That isolation is what the position discussion later comes back to.
-->

---

# Who draws what

- GTK apps draw their own title bar, shadows and resize edges
- Mutter owns policy: move, resize, tiling, focus, stacking
- The client can ask: maximize, fullscreen, minimize
- The compositor can refuse or adjust any request
- X11 apps through XWayland get frames drawn by Mutter

<!--
On GNOME, GTK applications use client-side decorations: the title bar is part of the app's own window. But decisions about the window, where it goes, how it stacks and whether it is tiled, belong to the compositor. The client can only make requests.
-->

---

# Why you cannot set an absolute position

![bg right:48% fit](../images/generated/position-ownership.svg)

- `xdg_toplevel` has no set-position request
- Clients do not know where their window is
- `gtk_window_move()` was removed in GTK4
- A client can only ask Mutter to start an interactive move
- That request needs a real user input event

<!--
Compare the two diagrams. In X11 a client could tell the server to put a window at x and y, and a window manager might adjust it. In Wayland there is simply no such request. The compositor tells the client its size, and the position is never exposed. GTK3 had gtk_window_move; GTK4 removed it because there is nothing to implement it with on Wayland. The only related request is a move that starts from a pointer or touch event the user generated.
-->

---

# Why the protocol is built this way

- Security: no spying on or spoofing other windows
- The compositor owns multi-monitor and scaling layout
- A window may be tiled, maximized or on another workspace
- The output might be rotated, remote or absent
- One policy in one place keeps behaviour consistent

<!--
Each reason follows from the design goal that clients are isolated. If an app knew its absolute position it could infer what is behind it, or place itself over a password dialog. And absolute coordinates stop making sense when the layout can change under the window: tiled, moved to another workspace, shown on a rotated or fractionally scaled monitor.
-->

---

# Workarounds and trade-offs

- Popups and menus use `xdg_positioner`, relative to their parent
- Mutter places new windows; `center-new-windows` in `org.gnome.mutter`
- A Shell extension runs in the compositor and can call `Meta.Window.move_frame`
- XWayland apps can still position themselves
- Layer-shell, used elsewhere for panels, is not supported by Mutter

<!--
Applications that really need placement have a few options. Popups can be positioned relative to their parent window with a positioner object. The user can ask Mutter to centre new windows. An extension has full access inside the compositor and can move windows, which is how tiling and window-placement extensions work. X11 applications running under XWayland still use the old model, which is why they behave differently. Other compositors expose extra protocols such as layer-shell, but Mutter does not implement it.
-->

---

<!-- _class: divider -->

# 7. Identity, registration and access
### The XDG deep dive

---

# What XDG is

- XDG: the X Desktop Group, now called freedesktop.org
- The "X" is history: nothing here needs X11
- Shared specifications that let GNOME, KDE and others interoperate
- Base Directory and Desktop Entry: where things live, how apps describe themselves
- MIME Applications, Autostart, Icon Theme
- `xdg-shell` (Wayland windows), `xdg-desktop-portal` (permissions)
- Not X11's XAuthority: that one is a login cookie

<!--
XDG stands for X Desktop Group. It was the group, founded around 2000, that coordinated the desktops of the X11 era, and it later became freedesktop.org. The name stuck even though the "X" no longer means much: the specifications are used on Wayland desktops, and the Wayland window protocol is even called xdg-shell. The prefix survives in environment variables such as XDG_RUNTIME_DIR, in directory names and in protocol names, so it is worth knowing what it means. XDG is the glue that lets different desktops and applications cooperate: an app written for GTK can be installed on a KDE desktop and still show up in the menu, open the right files and ask for permissions the same way. Despite the shared "X", XDG has nothing to do with X11's XAuthority file. XAuthority holds the secret cookie an X11 client presents to connect to the X server, while XDG only defines conventions. In this section we use five of them: the directory layout, the desktop entry file, the xdg-shell window protocol, the activation protocol and the portals.
-->

---

# Where things live

- `XDG_DATA_HOME` is `~/.local/share`; `XDG_CONFIG_HOME` is `~/.config`
- `XDG_DATA_DIRS` defaults to `/usr/local/share:/usr/share`
- `XDG_RUNTIME_DIR` is `/run/user/<uid>`
- It is a per-user tmpfs, created by logind at login
- It holds the Wayland, D-Bus and PipeWire sockets
- Removed when your last session ends

<!--
The Base Directory specification says where an application finds its data and settings, and which directories are searched in order. The runtime directory matters most for this talk: logind creates it when you log in, it is private to your user, and it is where the Wayland socket lives. That is why a client needs no network address to find the compositor.
-->

---

# Registration by desktop file

- A `.desktop` file describes the app: name, icon, command
- System: `/usr/share/applications`
- User: `~/.local/share/applications`
- `Exec` is the command, `Icon` the icon name
- `DBusActivatable=true` lets the bus start the app
- `MimeType` says which files it can open
- This file puts the app in the Shell's app grid

<!--
Nothing "installs" an application into GNOME except a desktop entry file in one of the data directories. The Shell reads these to build the app grid and search results. Package managers drop the file in place; a user can add one under the home directory. Flatpak exports its entries into the same search path. The tool desktop-file-validate checks the syntax.
-->

---

<!-- _class: diagram -->

# One identity, four places

![h:500](../images/generated/identity.svg)

<!--
The point of this diagram is that a single string ties everything together. The application ID is set in the GTK code, claimed on the D-Bus session bus, sent to Mutter as the Wayland app_id, and used as the name of the desktop file. When all four agree, the Shell can match a window to its icon, group its windows in the Dash and pick up its settings. When they differ you get the classic symptoms: a generic icon, windows that do not group, or a second Dash entry.
-->

---

# How apps get launched

- The Shell launches an app from its desktop file
- On systemd sessions, each app gets its own transient scope
- Names look like `app-gnome-<id>-<pid>.scope`
- Scopes let systemd track, limit and stop the app
- Portals can use the scope to find the app ID
- With `DBusActivatable`, the bus starts the app on demand

<!--
When you click an icon, the Shell starts the process inside a transient systemd scope under your user manager. That gives the app its own control group: resources can be tracked and limited, and the whole group is cleaned up together. It also gives the system a way to tell which app a process belongs to, which the portals use for unsandboxed programs. For apps that support it, D-Bus activation starts them by sending a message to their application ID.
-->

---

# Focus and xdg-activation

- A client cannot simply raise its own window
- The launcher hands the app an activation token
- The app presents the token when it opens a window
- Mutter decides: give focus, or show "is ready"
- `xdg-foreign` lets a dialog parent to another app's window

<!--
Focus stealing is a long-standing desktop annoyance, so Wayland closes it by design. The token proves that the user's own action started the launch. Without a valid token Mutter shows a notification instead of jumping to the new window. A second protocol, xdg-foreign, lets one client attach a window to a window owned by another client; that is how the portal's file chooser can appear on top of, and modal to, the requesting app.
-->

---

# The starting point for access

- Opening the socket makes you a client of the compositor
- You can draw your windows and receive your own input
- Core Wayland has no way to read other windows' pixels
- Or to see keystrokes sent to other windows
- Isolation comes from the protocol, not from a policy file
- X11 apps in XWayland can still watch each other
- Compare X11: one XAuthority cookie unlocked everything

<!--
Here is the honest baseline. Any process of your user can connect to the socket, and it then has exactly the abilities the protocol gives: its own surfaces and its own input. The protocol simply offers no way to capture the screen or log keys for other clients. That is a strong property, because it does not depend on a configuration being right. The exception is X11 apps running under XWayland, which keep the X11 behaviour among themselves. Compare this with X11 itself, where authentication meant presenting the XAuthority cookie, and any client that had it could read every window and every keystroke on that display.
-->

---

# Privileged things go through the compositor

- Screen capture: `org.gnome.Mutter.ScreenCast` on the session bus
- Screenshots: `org.gnome.Shell.Screenshot`
- Remote control: `org.gnome.Mutter.RemoteDesktop`
- Only an allow-list of trusted callers may use them directly
- Everyone else must ask through a portal

<!--
Capabilities that the protocol does not give clients still exist, because the Shell itself needs them. They are exposed as D-Bus interfaces on the compositor. Those interfaces are guarded: direct access is limited to trusted callers, and ordinary applications go through the portal, which asks the user.
-->

---

<!-- _class: diagram -->

# xdg-desktop-portal

![w:1100](../images/generated/portal.svg)

<!--
This is the central mechanism for access control on the modern desktop. The application calls a portal method, for example open a file. The request goes to the xdg-desktop-portal service on the session bus, which hands it to a backend, here the GNOME one. The backend shows a dialog drawn by the trusted desktop, not by the app, and the user picks a file. Only the choice goes back to the application, and the app never sees the rest of the file system. The same pattern covers screenshots, screen sharing, the camera, location and more.
-->

---

# Remembered decisions

- The permission store keeps what the user decided
- Service: `org.freedesktop.impl.portal.PermissionStore`
- Stored per app ID, per permission table
- Review and revoke in GNOME Settings
- Also from the command line: `flatpak permissions`
- Next time the portal can skip the prompt

<!--
Some portals ask once and remember. The permission store is a small database in the user's data directory that maps application IDs to granted or denied permissions. The Settings application shows these per app, and the user can revoke them there. Command-line examples for this go in the commands section.
-->

---

# Sandboxing with Flatpak

- Manifest lists what the app may access
- `--socket=wayland`, `--filesystem=...`, `--talk-name=...`
- Enforced with bubblewrap, namespaces and seccomp
- The session bus is filtered by `xdg-dbus-proxy`
- The app ID comes from `/.flatpak-info`
- So portals can trust who is asking

<!--
A Flatpak sandbox turns the permission model into something enforced by the kernel. The manifest declares sockets, devices, files and bus names the app needs, and anything not declared is simply not visible. Because the sandbox writes the app ID into a file that the app cannot change, a portal can trust the identity of a sandboxed caller. That is a stronger guarantee than for ordinary host applications.
-->

---

# Where RHEL differs

- Most desktop apps on RHEL are not sandboxed
- Flatpak is available, but Flathub is not set up by default
- SELinux confines system services
- Ordinary user apps run as `unconfined_t`
- System D-Bus policy lives in `/usr/share/dbus-1/system.d`
- Privileged actions go through polkit rules

<!--
On RHEL the typical desktop application is an RPM running with the user's full rights, so the portal can only identify it from its control group, not from a sandbox file. SELinux still protects the system: services are confined. But the default policy leaves the user's own applications unconfined. Flatpak is available and supported, but the Flathub remote is not configured out of the box, so sandboxed apps are a deliberate choice rather than the default.
-->

---

<!-- _class: divider -->

# 8. Supporting services
### What else runs in a session

---

# Settings

- `dconf` is the settings database behind GSettings
- Schemas define the keys: `/usr/share/glib-2.0/schemas`
- Your values: `~/.config/dconf/user`
- Admins set defaults and locks in `/etc/dconf/db/*.d`
- `gnome-control-center` is the Settings application
- `gnome-settings-daemon` applies them to the system
- Small helpers: power, keyboard, media keys, color, date and time

<!--
Almost every GNOME setting is a key in GSettings, stored in dconf. The schema says what keys exist and their defaults, and the user's choices are written to a small binary database in the home directory. On RHEL the administrator can set site-wide defaults and also lock keys so that users cannot change them, which is how corporate desktops are managed. The Settings application only edits keys. The settings daemon is what reacts: it dims the screen, handles the volume keys, adjusts colour and keeps the clock in sync. On current releases each helper is a separate systemd user unit.
-->

---

# PipeWire and WirePlumber

- PipeWire is the media server for audio, video and cameras
- Replaces PulseAudio and JACK for most apps
- `pipewire-pulse` keeps old PulseAudio clients working
- WirePlumber decides what connects to what
- Screen sharing is a PipeWire video stream
- The stream starts in Mutter's ScreenCast, through a portal

<!--
PipeWire is a graph of audio and video streams. Applications, speakers, microphones and cameras are nodes, and WirePlumber is the session manager that applies the routing policy, such as moving a call to the headset when it is plugged in. It matters for this talk because screen sharing uses the same machinery: Mutter produces the frames, the portal asks the user for permission, and the application receives them as a PipeWire stream. Fedora uses PipeWire by default and recent RHEL releases do as well.
-->

---

# Search, files and data

- `localsearch` indexes files for Shell search
- It stores results in `tinysparql`, a small database
- GVfs adds virtual filesystems: trash, network shares, phones
- Evolution Data Server holds calendars and contacts
- GNOME Online Accounts stores account sign-ins
- Each one is a D-Bus service started on demand

<!--
These are the background services that make the desktop feel integrated. The search results in the Overview come from localsearch, formerly Tracker. GVfs extends file access beyond local disks and appears in the file manager. Evolution Data Server is the shared backend for calendar and contacts, which is why the Shell's calendar drop-down knows your appointments even if you never open an email client. All of them use the bus activation pattern from section 4, so they only run when something asks for them.
-->

---

# Secrets

- Passwords and tokens live in the Secret Service
- It is the D-Bus API `org.freedesktop.secrets`
- RHEL: `gnome-keyring`; Fedora 45 replaces it with `oo7`
- `gnome-keyring` also offers PKCS#11 and SSH agent support
- Your login password unlocks it, through PAM
- Once unlocked, any app running as you can read it
- Sandboxed apps get only their own key, via the Secret portal

<!--
Applications need a safe place for credentials, and the Secret Service API is the shared answer. The keyring is encrypted, and it is unlocked at login by a PAM module using the same password you just typed, which connects this slide to the login section. The provider behind the API is changing, and which one you have depends on the release. gnome-keyring has long been the implementation, and it is a broader framework: besides the Secret Service it ships a PKCS#11 module for certificates and keys, SSH agent support and its own portal. oo7 is a newer implementation written in Rust. As packaged in Fedora 45 it provides the Secret Service, the Secret portal and a PAM module, and its package declares that it obsoletes gnome-keyring older than version 51, so upgrading to Fedora 45 replaces the old daemon. Applications see the same D-Bus API either way, and so does the graphical tool called Passwords and Keys, which is Seahorse. Seahorse is not the keyring itself but an ordinary client of the Secret Service, built on libsecret, and it works with either provider; its GnuPG and OpenSSH key lists come from other sources. The password dialog you see when the keyring needs unlocking is not Seahorse either. The daemon asks a prompter over D-Bus, and on current GNOME the name org.gnome.keyring.SystemPrompter is owned by gnome-shell, so the Shell draws it, much like it does for polkit. The name still says keyring because it is gcr's interface, shared by every provider. When you change your login password, the PAM password stack should also change the keyring password; if a stack does not include the matching module, the two drift apart and the prompter asks for the old one. On one Fedora 45 workstation checked, the passwd stack listed only pam_gnome_keyring, which is not installed there, so this is worth testing on your own systems. SSH agent duty on current GNOME is handled by gcr-ssh-agent. Access control is coarse. The unlock applies to the whole keyring, not to one application, so once it is unlocked any unsandboxed process running as the same user can read every item through the bus. The encryption protects against other users and against theft of the files, not against another of your own programs. The exception is sandboxed applications: Flatpak apps are not given the secrets bus name and use the Secret portal, which returns a key specific to that application, stored as an item such as Application key for the app ID. The app then encrypts its own data with it. Ways to reduce the exposure are sandboxing sensitive apps, keeping high-value secrets in a separate keyring that stays locked until used, and SELinux confinement. I have not tested how oo7 behaves, but the API itself defines no per-application access. Two things to confirm before presenting: what your RHEL release ships (I expect gnome-keyring), and whether oo7 covers the PKCS#11 role, which I have not checked. I have not found the projects' stated reasons for the change, so none are given here.
-->

---

<!-- _class: diagram -->

# Service map

![h:540](../images/generated/service-map.svg)

<!--
Read this as who starts what and who talks to whom. gnome-session and the systemd user manager start the Shell and the three groups of helper services. Applications reach those services directly over D-Bus or PipeWire, and the Shell uses the settings daemon. Most of these services are activated on demand, so the list of processes you see in a running session varies with what you have used.
-->

---

<!-- _class: divider -->

# 9. Putting it together
### Boot to first frame

---

# Walkthrough: power-on to app

1. Firmware, kernel and systemd start: [Boot to login](#17)
2. GDM runs the greeter, PAM checks you
3. logind creates the session and hands over devices
4. gnome-session starts the Shell and the services
5. Mutter draws the first frame: [Shell and Mutter](#36)
6. Your app asks for a window: [Anatomy of a window](#44)
7. Privileged steps go through polkit: [D-Bus and PolicyKit](#26)

<!--
This is the whole story in one pass. The first three steps are the login, covered in section 3. Then the user session builds the desktop, and Mutter puts the first frame on screen. When you start an application it uses the identity and permission mechanisms from section 7, and anything that needs privilege goes through D-Bus and polkit as in section 4.
-->

---

# Diagnostics: where to look

- Login loop or failure: `journalctl -b -u gdm`, PAM
- Black screen after login: `journalctl -b /usr/bin/gnome-shell`
- No icon, windows not grouped: app ID and desktop file
- Shell misbehaves: `gnome-extensions disable <uuid>`
- Missing password prompt: polkit agent and `pkcheck`
- Portal dialog missing: `busctl --user monitor`
- More in [Hands-on: commands](#78)

<!--
These are the first things to try for common symptoms, and each one points back to a layer of the stack. The commands are covered in more detail in the hands-on section.
-->

---

# Summary

- A desktop is layers; each one starts the next
- Mutter is display server, window manager and compositor
- Wayland isolates clients; the compositor owns the layout
- Logins go through GDM, PAM and logind
- D-Bus carries messages; polkit approves privileged ones
- Portals and Flatpak control what apps may do
- Extensions run inside the Shell, without a sandbox

<!--
If the audience remembers one thing, it should be the layering. Each layer is started by the one below, and each has a clear job. Many of the behaviours that surprise people, such as no window positioning, permission dialogs or a crash taking the session with it, follow from that design.
-->

---

# Further reading

- Wayland: wayland.freedesktop.org
- freedesktop.org specifications: specifications.freedesktop.org
- GNOME Shell and Mutter: gitlab.gnome.org/GNOME
- GJS guide for extensions: gjs.guide
- Portals: flatpak.github.io/xdg-desktop-portal
- systemd, logind, polkit: their man pages and docs
- RHEL documentation: docs.redhat.com

<!--
These are starting points rather than an exhaustive list. The man pages for loginctl, systemd, pam and polkit are good references on any of these machines.
-->

---

<!-- _class: divider -->

# 10. Hands-on: commands
### Look inside a running desktop

---

# About these commands

- Run as your normal user unless a slide says otherwise
- Examples were checked on Fedora 45 (GNOME 51)
- RHEL 9 and 10 ship older GNOME; check with `command -v`
- `gdctl` only exists on newer GNOME releases
- Each slide links back to the architecture it explores

<!--
The earlier sections explain how the desktop is built. This section is the other half: commands that let you see each layer on a live system. Sample output was taken from a Fedora 45 test machine with the user name changed. Some tools are newer than the GNOME version on RHEL 9 or RHEL 10, so run command -v first to see whether a tool is installed.
-->

---

# Commands at a glance

| Area | Commands | Explains |
|---|---|---|
| Sessions and seats | `loginctl` | [Boot to login](#17) |
| Services and logs | `systemctl`, `journalctl` | [Boot to login](#17) |
| D-Bus | `busctl`, `gdbus`, `dbus-monitor` | [D-Bus and PolicyKit](#26) |
| PolicyKit | `pkaction`, `pkcheck` | [D-Bus and PolicyKit](#26) |
| Displays | `gdctl`, `$XDG_SESSION_TYPE` | [X11 vs. Wayland](#7) |
| Shell and settings | `gnome-extensions`, `gsettings`, `dconf` | [Shell and Mutter](#36) |
| Apps and permissions | `gio`, `gapplication`, `flatpak` | [Identity and access](#54) |
| Remote desktop | `grdctl` | [Identity and access](#54) |

<!--
This is the map for the rest of the section. Each row is an area of the desktop, the commands that let you look at it on a live system, and the architecture section that explains what you are looking at. The next slides take the areas in this order, with examples.
-->

---

# Sessions and seats

```
$ loginctl list-sessions
SESSION  UID USER   SEAT   CLASS  TTY
      2 1000 alice  seat0  user   tty2

$ loginctl show-session 2 -p Type -p State
Type=wayland
State=active
```

- `Type=wayland` confirms the Wayland session
- `loginctl seat-status seat0` lists the seat's devices
- `CLASS`: `user` is a login, `greeter` the login screen, `manager` your `systemd --user`
- Architecture: [Boot to login](#17)

<!--
logind tracks every login as a session and attaches graphical sessions to a seat, the group of devices (screen, keyboard, mouse) that belong together. The Type field tells you whether the session is Wayland, X11 or a text console, which settles the Wayland question for any machine in one line.
-->

---

# Services and logs

```
$ systemctl status gdm
$ systemctl --user list-units --type=service
$ journalctl -b -u gdm
$ journalctl -b /usr/bin/gnome-shell
```

- System services and your user manager are separate
- A path argument selects the logs of that program
- Architecture: [Boot to login](#17)

<!--
systemctl without options talks to the system manager; with --user it talks to your own manager, which starts the session's services. journalctl accepts a program path as a filter, which is a quick way to read only the messages that the Shell itself wrote this boot.
-->

---

# Inspecting D-Bus

```
$ busctl --user list          # session bus
$ busctl list                 # system bus
$ busctl --user tree org.freedesktop.portal.Desktop
$ busctl --user introspect org.freedesktop.portal.Desktop \
      /org/freedesktop/portal/desktop
```

- Columns show process, unit and session of each name owner
- `(activatable)` names start on demand
- Architecture: [D-Bus and PolicyKit](#26)

<!--
busctl lists the names on a bus together with the process that owns each one. Names marked activatable have no process yet; the bus will start the service the first time someone calls it. Tree and introspect show the objects, methods and signals a service offers, which is how you find out what an interface really does.
-->

---

# Watching D-Bus messages live

```
$ busctl --user monitor org.freedesktop.portal.Desktop
$ dbus-monitor --session \
    "interface='org.freedesktop.portal.Request'"
# system bus needs root:
$ sudo busctl monitor org.freedesktop.login1
```

- Shows each call, reply and signal with sender and destination
- Try it while a file chooser opens
- Architecture: [Identity and access](#54)

<!--
This is the best way to make the portal flow real. Start the monitor, then open a file chooser in any app, and you can see the request go to the portal, the response signal coming back and which process sent each message. The same technique works for logind and polkit on the system bus.
-->

---

# PolicyKit

```
$ pkaction --verbose --action-id org.freedesktop.login1.reboot
org.freedesktop.login1.reboot:
  description:       Reboot the system
  implicit any:      auth_admin_keep
  implicit active:   yes

$ pkcheck --action-id org.freedesktop.login1.reboot --process $$
```

- Defaults depend on who asks: remote, inactive or active session
- `pkcheck` exit code 2 means authentication is needed
- Rules: `/usr/share/polkit-1/rules.d`, `/etc/polkit-1/rules.d`

<!--
pkaction shows the default policy for an action. For the reboot action, a user on the active local session may proceed without a password, but anyone else must authenticate as an administrator. Site-specific rules are JavaScript files in the rules directories, and they override these defaults. Architecture: see the PolicyKit slides in section 4.
-->

---

# Displays and the compositor

```
$ echo $XDG_SESSION_TYPE $WAYLAND_DISPLAY
wayland wayland-0
$ ls $XDG_RUNTIME_DIR | grep -E 'wayland|bus|pipewire'
$ gdctl show
$ sudo libinput list-devices
$ pgrep -a Xwayland
```

- Session type and the compositor's socket name
- `gdctl show` prints monitors, modes and scale (newer GNOME)
- `libinput list-devices` lists every physical input device
- A running `Xwayland` means X11 apps are in use
- Architecture: [X11 vs. Wayland](#7), [Mutter](#36)

<!--
These commands connect the architecture to the running system. The environment variables name the display protocol and the socket, the runtime directory shows the sockets themselves, gdctl reads the display layout from Mutter, and pgrep shows whether XWayland is running because some legacy application needed it.
-->

---

# Extensions and settings

```
$ gnome-extensions list --enabled
$ gnome-extensions info <uuid>
$ gnome-extensions disable <uuid>
$ gsettings get org.gnome.mutter center-new-windows
$ dconf watch /
```

- `dconf watch /` prints every setting as it changes
- Looking Glass: press `Alt+F2`, type `lg`
- Architecture: [Shell and Mutter](#36)

<!--
gnome-extensions manages extensions from the command line; disabling a misbehaving one is the first step when the Shell acts up. gsettings reads and writes the configuration keys we mentioned earlier, and dconf watch is a nice live demo: change a setting in the Settings app and watch the key appear. Looking Glass is the Shell's built-in inspector and JavaScript console.
-->

---

# Apps and permissions

```
$ desktop-file-validate hello.desktop
$ gio launch ~/.local/share/applications/hello.desktop
$ gapplication list-apps
$ flatpak permissions
$ flatpak info --show-permissions org.example.App
```

- Check the desktop file, then launch it as the Shell would
- `gapplication list-apps` shows apps with a D-Bus activation file
- Architecture: [Identity and access](#54)

<!--
These commands follow the registration story from section 7. Validate the desktop file, launch it the way the Shell does, and see which applications the bus can activate. For sandboxed apps, flatpak permissions shows what the portals remember, and flatpak info shows what the manifest allows.
-->

---

# Remote desktop (grdctl)

```
$ grdctl status
$ grdctl rdp enable
$ grdctl rdp set-tls-cert cert.pem
$ grdctl rdp set-tls-key key.pem
```

- GNOME Remote Desktop shares the session over RDP
- RDP needs a TLS certificate and key
- Uses Mutter's ScreenCast and RemoteDesktop interfaces
- Run `grdctl --help` for the full list

<!--
Remote sessions build on the compositor interfaces from section 7: Mutter's ScreenCast and RemoteDesktop D-Bus APIs supply the video and accept the input. grdctl configures the service. This is a brief look because remote sessions are a topic of their own.
-->

---

<!-- _class: divider -->

# 11. Bonus: Plymouth
### The boot splash before the desktop

---

# What Plymouth is

- Boot splash and early graphical screen
- Runs from the initramfs (dracut plymouth module)
- Starts before the root filesystem is mounted
- Keeps running while systemd takes over

<!--
Plymouth is what you see between the bootloader and the login screen: the logo, the spinner and any early prompts. It starts inside the initramfs, before the real root filesystem is available, and carries on through the switch to the real system, so the screen stays continuous.
-->

---

# How it draws

- DRM/KMS, with a framebuffer fallback
- Same kernel interface Mutter uses later
- Themes are plugins: spinner, bgrt
- `bgrt` reuses the firmware logo for a smooth start

<!--
Plymouth draws straight to the kernel's display interface, the same DRM and KMS layer the compositor will use later, with a plain framebuffer as a fallback. Themes are plugins. The bgrt theme starts from the logo the firmware already put on screen, which avoids a visible jump at the start of boot.
-->

---

# Why it matters beyond looks

- Prompt for the disk-unlock passphrase (LUKS)
- Routed through `systemd-ask-password`
- Hides console messages during boot
- Without it, the prompt appears on a text console

<!--
It is not only cosmetic. If the disk is encrypted, the passphrase prompt is shown by Plymouth, and systemd routes the question there through its ask-password mechanism. Plymouth also hides the boot messages, which you can show again with a key press.
-->

---

<!-- _class: diagram -->

# Handoff to the desktop

![h:540](../images/generated/plymouth.svg)

<!--
The last job is the handoff. GDM tells Plymouth that a transition is coming, starts the greeter, and once the greeter has drawn its first frame it tells Plymouth to quit while keeping the splash on screen. That avoids a flicker or a black screen between the boot splash and the login screen. The exact calls are from memory of the GDM source, so please check them if you quote them.
-->

---

# Controlling it

- Kernel arguments: `rhgb quiet`, `plymouth.enable=0`
- `plymouth-set-default-theme`
- Rebuild the initramfs with `dracut -f`
- `rhgb` is Red Hat Graphical Boot, the RHEL name

<!--
To see the boot messages instead, remove rhgb and quiet from the kernel command line, or add plymouth.enable=0. A new theme needs the initramfs to be rebuilt with dracut so that it is available early in boot.
-->
