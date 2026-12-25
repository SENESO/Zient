// Copyright 2026 Zient contributors
// SPDX-License-Identifier: GPL-3.0-only
//
// Zient's login-screen page. It is ours; every other file in this tree is
// upstream's. It uses their page API and their widgets, so it reads like any
// other page in Settings.

use cosmic::iced::Alignment;
use cosmic::widget::{self, icon, list_column, row, settings, text};
use cosmic::{Apply, Element, Task};
use cosmic_settings_page::{self as page, Section, section};
use serde::{Deserialize, Serialize};
use slotmap::SlotMap;
use std::path::PathBuf;

/// The buttons the login screen always draws. None of them can be switched
/// off, and the page says why beside each one.
pub struct Fixed {
    pub title: &'static str,
    pub reason: &'static str,
}

pub const FIXED: &[Fixed] = &[
    Fixed {
        title: "Power",
        reason: "The only way to shut the machine down without signing in.",
    },
    Fixed {
        title: "Restart",
        reason: "The only way to restart without signing in, which is what a stuck machine needs.",
    },
    Fixed {
        title: "Accessibility",
        reason: "Where the on-screen keyboard and the zoom are turned on before signing in.",
    },
    Fixed {
        title: "Keyboard layout",
        reason: "A password typed in the wrong layout cannot be corrected anywhere else.",
    },
    Fixed {
        title: "Network",
        reason: "A machine with no network cannot sign in to a network account, and cannot be fixed from here.",
    },
    Fixed {
        title: "Battery",
        reason: "Shown only on a machine that has a battery; it is the only warning before the machine dies.",
    },
];

/// Buttons that may be switched off, by their name in the config file.
/// Empty today: every button on the login screen is one of the fixed ones
/// above. A button added here appears on this page with a switch, by itself.
pub const OPTIONAL: &[(&str, &str)] = &[];

/// What the login screen reads for one account. The greeter's daemon reads the
/// same file, with the same field names, from
/// `~/.config/zient/login-screen.ron`. Anything missing or unreadable leaves
/// the fixed set drawn.
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct LoginScreenConfig {
    pub turned_off: Vec<String>,
}

#[derive(Clone, Debug)]
pub enum Message {
    /// An optional button was switched on or off, by config name.
    Toggle(String, bool),
    /// The file could not be written; the page says so instead of pretending.
    WriteFailed(String),
}

pub struct Page {
    entity: page::Entity,
    config: LoginScreenConfig,
    path: Option<PathBuf>,
    note: Option<String>,
}

impl Default for Page {
    fn default() -> Self {
        let path = std::env::var_os("HOME")
            .map(PathBuf::from)
            .map(|home| home.join(".config").join("zient").join("login-screen.ron"));
        let config = path
            .as_ref()
            .and_then(|path| std::fs::read_to_string(path).ok())
            .and_then(|text| ron::from_str::<LoginScreenConfig>(&text).ok())
            .unwrap_or_default();
        Self {
            entity: page::Entity::default(),
            config,
            path,
            note: None,
        }
    }
}

impl Page {
    fn is_on(&self, name: &str) -> bool {
        !self.config.turned_off.iter().any(|off| off == name)
    }

    /// Write the file the greeter's daemon reads, beside it and then rename, so
    /// a half-written file is never read.
    fn save(&mut self) {
        let Some(path) = self.path.clone() else {
            self.note = Some("No home directory to write this to.".to_string());
            return;
        };
        if let Some(dir) = path.parent() {
            if let Err(why) = std::fs::create_dir_all(dir) {
                self.note = Some(format!("Could not make {}: {why}", dir.display()));
                return;
            }
        }
        let text = match ron::ser::to_string_pretty(&self.config, ron::ser::PrettyConfig::default())
        {
            Ok(text) => text,
            Err(why) => {
                self.note = Some(format!("Could not write the choice: {why}"));
                return;
            }
        };
        let temporary = path.with_extension("ron.new");
        if let Err(why) = std::fs::write(&temporary, text) {
            self.note = Some(format!("Could not write {}: {why}", temporary.display()));
            return;
        }
        if let Err(why) = std::fs::rename(&temporary, &path) {
            self.note = Some(format!("Could not save {}: {why}", path.display()));
            return;
        }
        self.note = Some("Saved. It applies at the next sign-in.".to_string());
    }

    pub fn update(&mut self, message: Message) -> Task<crate::pages::Message> {
        match message {
            Message::Toggle(name, on) => {
                self.config.turned_off.retain(|off| off != &name);
                if !on {
                    self.config.turned_off.push(name);
                }
                self.save();
            }
            Message::WriteFailed(note) => self.note = Some(note),
        }
        Task::none()
    }
}

impl page::Page<crate::pages::Message> for Page {
    fn set_id(&mut self, entity: page::Entity) {
        self.entity = entity;
    }

    fn content(
        &self,
        sections: &mut SlotMap<section::Entity, Section<crate::pages::Message>>,
    ) -> Option<page::Content> {
        Some(vec![sections.insert(fixed()), sections.insert(optional())])
    }

    fn info(&self) -> page::Info {
        page::Info::new("zient-login", "system-lock-screen-symbolic")
            .title("Login screen")
            .description("The buttons on the login screen and what it shows behind them")
    }
}

impl page::AutoBind<crate::pages::Message> for Page {}

fn fixed() -> Section<crate::pages::Message> {
    Section::default()
        .title("Buttons")
        .view::<Page>(move |_binder, _page, section| {
            let mut list = list_column().title(&section.title);
            for fixed in FIXED {
                list = list.add(
                    settings::item::builder(fixed.title)
                        .description(fixed.reason)
                        .control(
                            row()
                                .align_y(Alignment::Center)
                                .spacing(8)
                                .push(icon::from_name("changes-prevent-symbolic").size(16).apply(Element::from))
                                .push(text::caption("Fixed")),
                        ),
                );
            }
            list.apply(Element::from)
        })
}

fn optional() -> Section<crate::pages::Message> {
    Section::default()
        .title("Optional buttons")
        .view::<Page>(move |_binder, page, section| {
            let mut list = list_column().title(&section.title);
            if OPTIONAL.is_empty() {
                list = list.add(
                    settings::item::builder("Every button is fixed")
                        .description(
                            "There is no optional button today. When one is added it appears here with a switch.",
                        )
                        .control(icon::from_name("dialog-information-symbolic").size(16).apply(Element::from)),
                );
            } else {
                for (name, title) in OPTIONAL {
                    let on = page.is_on(name);
                    let name = name.to_string();
                    list = list.add(
                        settings::item::builder(*title)
                            .description("Switch this off and the login screen stops drawing it.")
                            .control(
                                widget::toggler(on).on_toggle(move |on| {
                                    crate::pages::Message::ZientLogin(Message::Toggle(
                                        name.clone(),
                                        on,
                                    ))
                                }),
                            ),
                    );
                }
            }
            if let Some(note) = &page.note {
                list = list.add(text::caption(note.clone()));
            }
            list.apply(Element::from)
        })
}
