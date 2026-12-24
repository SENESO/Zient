//! The Zient login screen.
//!
//! This is the first real version, and its job is narrow: prove that a screen
//! drawn with the toolkit the desktop is drawn with looks like it belongs to
//! the desktop. It lays out the clock, the date, the avatar, the name, the
//! password field and the four status items with libcosmic's own widgets and
//! the image's own icon theme, and nothing else.
//!
//! It does not authenticate anyone yet. What is inert is listed in
//! `INERT` below, and that list is the work for the next version.

use std::sync::atomic::{AtomicBool, Ordering};

use chrono::Local;
use cosmic::app::Settings;
use cosmic::iced::{Alignment, Length, Size, Subscription};
use cosmic::widget;
use cosmic::Element;

/// The stand-in picture, a real file that ships in the image. It is shown only
/// when the account has no picture of its own, and the report says so: it is the
/// one thing in this frame the system does not have for that account.
const STAND_IN: &str = "/usr/share/zient/avatar.jpg";

/// The wall, the file the image itself ships. The first version draws it as its
/// own background layer so the frame is a picture of the screen and not a
/// picture of a window; the session's wallpaper layer takes over later.
const WALLPAPER: &str = "/usr/share/backgrounds/zient/zient.png";
/// The name the desktop knows this program by.
const APP_ID: &str = "com.zient.Greeter";

/// Where the desktop keeps the picture a person chose for their account.
const ICON_DIR: &str = "/var/lib/AccountsService/icons";

/// What each control still needs before it does what it looks like it does.
const INERT: &[&str] = &[
    "password field: masks nothing, authenticates nothing - needs PAM",
    "keyboard control: does not change the layout - needs the localed/xkb path",
    "power control: does not power off - needs logind",
    "wifi and battery: show the theme's glyph, not this machine's state - need NetworkManager and UPower",
    "question mark and reset: no hint, no recovery - needs the account's hint and the reset flow",
    "avatar: a fixed picture, not the account's",
];

/// Say it out loud, on the one channel that survives a broken session: the
/// serial line. A screen that fails on the machine has nowhere else to speak.
fn say(message: &str) {
    use std::io::Write;
    eprintln!("zient-greeter: {message}");
    // The serial line is the best channel and the one this program usually
    // cannot have: it runs as the greeter user, and /dev/ttyS0 belongs to
    // another group. A file in /tmp is always writable, and a late boot probe
    // reads it back out to the serial line.
    for path in ["/dev/ttyS0", "/tmp/zient-greeter.log"] {
        if let Ok(mut out) = std::fs::OpenOptions::new().create(true).append(true).write(true).open(path) {
            let _ = writeln!(out, "zient-greeter: {message}");
        }
    }
}

fn settings() -> Settings {
    Settings::default()
        .size(Size::new(1280.0, 800.0))
        .client_decorations(false)
}

fn main() -> cosmic::iced::Result {
    std::panic::set_hook(Box::new(|info| {
        say(&format!("panicked: {info}"));
    }));
    say(&format!(
        "starting, app id {APP_ID}, wayland display {:?}, seat {:?}",
        std::env::var("WAYLAND_DISPLAY"),
        std::env::var("XDG_SESSION_TYPE")
    ));
    // This machine has no Vulkan adapter of its own; the compositor beside it
    // draws through GL. Ask wgpu for the GL backend rather than letting it pick
    // one it cannot have, and say which one was asked for.
    if std::env::var_os("WGPU_BACKEND").is_none() {
        std::env::set_var("WGPU_BACKEND", "gl");
    }
    say(&format!("renderer: WGPU_BACKEND={:?}", std::env::var("WGPU_BACKEND")));
    for line in INERT {
        say(&format!("inert: {line}"));
    }
    // The session that starts this program starts a compositor beside it, and
    // which of the two wins the race is not ours to know. So it waits.
    let mut attempt = 0;
    loop {
        attempt += 1;
        match cosmic::app::run::<App>(settings(), ()) {
            Ok(()) => {
                say("the screen exited cleanly");
                return Ok(());
            }
            Err(error) => {
                say(&format!("attempt {attempt} failed: {error}"));
                if attempt >= 20 {
                    return Err(error);
                }
                std::thread::sleep(std::time::Duration::from_millis(500));
            }
        }
    }
}

/// The account this screen is for, read from the system and not typed in.
///
/// The name is the account's own: on the live medium that is "Live session",
/// because that is what the medium's account is called, and a login screen that
/// prints anything else is inventing a person.
struct Account {
    name: String,
    picture: Option<String>,
}

fn account() -> Account {
    if let Ok(passwd) = std::fs::read_to_string("/etc/passwd") {
        for line in passwd.lines() {
            let fields: Vec<&str> = line.split(':').collect();
            if fields.len() < 7 {
                continue;
            }
            let uid: u32 = fields[2].parse().unwrap_or(0);
            if !(1000..65534).contains(&uid) {
                continue;
            }
            let user = fields[0];
            let gecos = fields[4].split(',').next().unwrap_or("").trim();
            let name = if gecos.is_empty() { user.to_string() } else { gecos.to_string() };
            let own = format!("{ICON_DIR}/{user}");
            let picture = if std::path::Path::new(&own).exists() {
                Some(own)
            } else {
                Some(STAND_IN.to_string())
            };
            return Account { name, picture };
        }
    }
    Account { name: String::new(), picture: None }
}

fn now() -> (String, String) {
    let local = Local::now();
    (
        local.format("%H:%M").to_string(),
        local.format("%A, %-d %B").to_string(),
    )
}

static SAID_VIEW: AtomicBool = AtomicBool::new(false);

struct App {
    core: cosmic::Core,
    time: String,
    date: String,
    password: String,
    account: Account,
}

#[derive(Debug, Clone)]
enum Message {
    Tick,
    Password(String),
}

impl cosmic::Application for App {
    type Executor = cosmic::executor::Default;
    type Flags = ();
    type Message = Message;
    const APP_ID: &'static str = crate::APP_ID;

    fn core(&self) -> &cosmic::Core {
        &self.core
    }

    fn core_mut(&mut self) -> &mut cosmic::Core {
        &mut self.core
    }

    fn init(core: cosmic::Core, _flags: ()) -> (Self, cosmic::Task<cosmic::Action<Message>>) {
        let (time, date) = now();
        let account = account();
        say("init: the core is built, about to return the app");
        eprintln!("zient-greeter: the account on this screen is {:?}", account.name);
        (
            Self {
                core,
                time,
                date,
                password: String::new(),
                account,
            },
            cosmic::Task::none(),
        )
    }

    fn subscription(&self) -> Subscription<Message> {
        cosmic::iced::time::every(std::time::Duration::from_secs(1)).map(|_| Message::Tick)
    }

    fn update(&mut self, message: Message) -> cosmic::Task<cosmic::Action<Message>> {
        match message {
            Message::Tick => {
                if !SAID_VIEW.swap(true, Ordering::Relaxed) {
                    say("update: the first tick arrived, so the event loop is running");
                }
                let (time, date) = now();
                self.time = time;
                self.date = date;
            }
            Message::Password(value) => self.password = value,
        }
        cosmic::Task::none()
    }

    fn view(&self) -> Element<'_, Message> {
        say("view: the first frame is being built");
        // The clock sits at the top, centred exactly: the two empty cells take
        // equal shares of the space, so the middle one lands on the centre line.
        let clock = widget::column![
            widget::text::title1(self.time.clone()),
            widget::text::body(self.date.clone()),
        ]
        .spacing(8)
        .align_x(Alignment::Center);

        // The machine's own state and the two controls that must stay
        // reachable. The glyphs are the image's own, by name, from its theme.
        let status = widget::row![
            status_icon("input-keyboard-symbolic"),
            status_icon("battery-symbolic"),
            status_icon("network-wireless-symbolic"),
            status_icon("system-shutdown-symbolic"),
        ]
        .spacing(16)
        .align_y(Alignment::Center);

        let top = widget::row![
            widget::container(widget::space::horizontal()).width(Length::Fill),
            widget::container(clock),
            widget::container(status)
                .width(Length::Fill)
                .align_x(Alignment::End),
        ]
        .padding(24)
        .align_y(Alignment::Start);

        let avatar = widget::container(
            widget::image(cosmic::iced::widget::image::Handle::from_path(
                self.account.picture.clone().unwrap_or_else(|| STAND_IN.to_string()),
            ))
            .content_fit(cosmic::iced::ContentFit::Cover)
            .width(Length::Fixed(50.0))
            .height(Length::Fixed(50.0)),
        );

        let field = widget::text_input::text_input("Password", &self.password)
            .on_input(Message::Password)
            .width(Length::Fixed(224.0));

        let person = widget::column![
            widget::container(avatar).width(Length::Fill).align_x(Alignment::Center),
            widget::container(widget::text::body(self.account.name.clone()))
                .width(Length::Fill)
                .align_x(Alignment::Center),
            widget::container(field).width(Length::Fill).align_x(Alignment::Center),
        ]
        .spacing(8)
        .padding([0, 0, 48, 0]);

        let screen = widget::column![
            top,
            widget::container(widget::space::vertical()).height(Length::Fill),
            person,
        ]
        .width(Length::Fill)
        .height(Length::Fill);

        // The wall fills the window without distortion and without bars, and
        // the screen sits on top of it. Scaled to cover, never stretched.
        let wall = widget::image(cosmic::iced::widget::image::Handle::from_path(WALLPAPER))
            .content_fit(cosmic::iced::ContentFit::Cover)
            .width(Length::Fill)
            .height(Length::Fill);

        // For one run: the simplest thing the toolkit can draw, and nothing
        // else. The event loop runs and view() is called, so if this does not
        // appear the toolkit is not presenting at all; if it does appear, the
        // stack that held the wall and the screen was the thing drawing nothing.
        let _ = (wall, screen);
        widget::container(widget::text::title1(self.time.clone()))
            .width(Length::Fill)
            .height(Length::Fill)
            .center_x(Length::Fill)
            .center_y(Length::Fill)
            .style(|_theme| cosmic::iced::widget::container::Style {
                background: Some(cosmic::iced::Color::from_rgb(0.10, 0.35, 0.15).into()),
                ..Default::default()
            })
            .into()
    }
}

fn status_icon(name: &str) -> Element<'static, Message> {
    widget::icon::from_name(name.to_string()).size(16).into()
}
