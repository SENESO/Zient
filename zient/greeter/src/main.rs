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

use chrono::Local;
use cosmic::app::Settings;
use cosmic::iced::{Alignment, Length, Size, Subscription};
use cosmic::widget;
use cosmic::Element;

/// The avatar the first version shows. A fixed file, installed by our identity
/// script; the real screen reads the account's own picture.
const AVATAR: &str = "/usr/share/zient/avatar.jpg";

/// The wall, the file the image itself ships. The first version draws it as its
/// own background layer so the frame is a picture of the screen and not a
/// picture of a window; the session's wallpaper layer takes over later.
const WALLPAPER: &str = "/usr/share/backgrounds/zient/zient.png";
const ACCOUNT: &str = "Eslam Ashraf";

/// What each control still needs before it does what it looks like it does.
const INERT: &[&str] = &[
    "password field: masks nothing, authenticates nothing - needs PAM",
    "keyboard control: does not change the layout - needs the localed/xkb path",
    "power control: does not power off - needs logind",
    "wifi and battery: show the theme's glyph, not this machine's state - need NetworkManager and UPower",
    "question mark and reset: no hint, no recovery - needs the account's hint and the reset flow",
    "avatar: a fixed picture, not the account's",
];

fn main() -> cosmic::iced::Result {
    for line in INERT {
        eprintln!("zient-greeter: inert: {line}");
    }
    let settings = Settings::default()
        .size(Size::new(1280.0, 800.0))
        .client_decorations(false);
    cosmic::app::run::<App>(settings, ())
}

fn now() -> (String, String) {
    let local = Local::now();
    (
        local.format("%H:%M").to_string(),
        local.format("%A, %-d %B").to_string(),
    )
}

struct App {
    core: cosmic::Core,
    time: String,
    date: String,
    password: String,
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
    const APP_ID: &'static str = "com.zient.Greeter";

    fn core(&self) -> &cosmic::Core {
        &self.core
    }

    fn core_mut(&mut self) -> &mut cosmic::Core {
        &mut self.core
    }

    fn init(core: cosmic::Core, _flags: ()) -> (Self, cosmic::Task<cosmic::Action<Message>>) {
        let (time, date) = now();
        (
            Self {
                core,
                time,
                date,
                password: String::new(),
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
                let (time, date) = now();
                self.time = time;
                self.date = date;
            }
            Message::Password(value) => self.password = value,
        }
        cosmic::Task::none()
    }

    fn view(&self) -> Element<Message> {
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
            widget::image(cosmic::iced::widget::image::Handle::from_path(AVATAR))
                .width(Length::Fixed(50.0))
                .height(Length::Fixed(50.0)),
        );

        let field = widget::text_input::text_input("Password", &self.password)
            .on_input(Message::Password)
            .width(Length::Fixed(224.0));

        let person = widget::column![
            widget::container(avatar).width(Length::Fill).align_x(Alignment::Center),
            widget::container(widget::text::body(ACCOUNT))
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

        cosmic::iced::widget::stack![wall, screen].into()
    }
}

fn status_icon(name: &str) -> Element<'static, Message> {
    widget::icon::from_name(name.to_string()).size(16).into()
}
