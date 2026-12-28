mod brief;
mod dialogs;
mod prepare;
mod review;

use engine::{Review, csv};
use std::rc::Rc;
use wasm_bindgen::prelude::*;
use wasm_bindgen_futures::{JsFuture, spawn_local};
use web_sys::{HtmlDialogElement, HtmlInputElement};
use yew::prelude::*;

#[wasm_bindgen(module = "/bridge.js")]
extern "C" {
    #[wasm_bindgen(catch)]
    async fn run(order: &[u8], closed: bool, locked: bool) -> Result<JsValue, JsValue>;
    fn download(text: &str, file: &str);
    #[wasm_bindgen(js_name=printDraft)]
    fn print_draft();
}

#[wasm_bindgen]
pub fn calculate(order: Vec<u8>, closed: bool, locked: bool) -> Result<String, JsError> {
    let report = engine::review(order, closed, locked).map_err(JsError::new)?;
    Ok(serde_json::to_string(&report)?)
}
#[wasm_bindgen]
pub fn mount(root: web_sys::Element) {
    yew::Renderer::<Planner>::with_root(root).render();
}

fn num(v: f64) -> String {
    format!("{v:.2}").replace('.', ",")
}
fn help(title: &'static str, body: &'static str) -> Html {
    let id = format!("tip-{}", title.replace(' ', "-"));
    html! {
        <span class="tip">
            <button popovertarget={id.clone()} class="tip-btn" aria-label={title}>
                <i aria-hidden="true">{"?"}</i>{title}<span class="chevron"/>
            </button>
            <span {id} class="pop" popover="auto">{body}</span>
        </span>
    }
}

#[derive(Properties, PartialEq)]
struct SceneProps {
    kind: &'static str,
    label: String,
    status: String,
    unit: usize,
    station: usize,
    frequency: u8,
}
#[function_component(Scene)]
fn scene_view(p: &SceneProps) -> Html {
    let motion = use_memo((), |_| {
        web_sys::window()
            .unwrap()
            .match_media("(prefers-reduced-motion: reduce)")
            .unwrap()
            .unwrap()
    });
    let paused = use_state_eq(|| motion.matches());
    {
        let paused = paused.clone();
        use_effect_with((), move |_| {
            let query = motion.clone();
            let changed = Closure::<dyn Fn()>::new(move || paused.set(query.matches()));
            motion.set_onchange(Some(changed.as_ref().unchecked_ref()));
            move || {
                motion.set_onchange(None);
                drop(changed);
            }
        });
    }
    let onclick = {
        let paused = paused.clone();
        Callback::from(move |_| paused.set(!*paused))
    };
    let action = if *paused {
        "Putar animasi"
    } else {
        "Jeda animasi"
    };
    html! {
        <div class={classes!("scene",p.kind)}>
            <line-scene kind={p.kind} unit={p.unit.to_string()} station={p.station.to_string()} frequency={p.frequency.to_string()} paused={paused.to_string()} aria-hidden="true" />
            <button {onclick} aria-label={format!("{action} · {}",p.label)} title={action}><span class={if *paused {"play"} else {"pause"}}/>{&p.label}</button>
            <span key={format!("{}-{}-{}",p.unit,p.station,p.frequency)} class={classes!("chip",((p.kind=="zone" && p.frequency>=75) || p.kind=="gate").then_some("danger"))}>{&p.status}</span>
        </div>
    }
}
fn scene(
    kind: &'static str,
    label: String,
    status: String,
    unit: usize,
    station: usize,
    frequency: u8,
) -> Html {
    html! { <Scene {kind} {label} {status} {unit} {station} {frequency}/> }
}

#[derive(Clone, Copy, PartialEq)]
enum Overlay {
    Rule,
    Info,
    Format,
    Export,
}
#[derive(Clone, Copy, PartialEq)]
enum Page {
    Prepare,
    Review,
    Draft,
}
struct Planner {
    input: Result<Vec<u8>, csv::Invalid>,
    file: NodeRef,
    name: String,
    closed: bool,
    tentative: bool,
    modal: NodeRef,
    overlay: Option<Overlay>,
    visible: bool,
    page: Page,
    report: Option<Rc<Review>>,
    proposed: bool,
    busy: Option<&'static str>,
    error: bool,
    focus_page: bool,
    checklist: [bool; 3],
}
enum Msg {
    ReadFile,
    SelectFile,
    Loaded(Result<Vec<u8>, csv::Invalid>),
    Name(String),
    Compute(bool),
    Evaluated(Option<Review>),
    Show(Overlay),
    Close,
    Rule(bool),
    Apply,
    Export,
    Print,
    Choose(bool),
    Back(Page),
    Check(usize),
}

impl Planner {
    fn navigate(&mut self, page: Page) {
        self.page = page;
        self.focus_page = true;
    }
    fn reset(&mut self) {
        self.report = None;
        self.proposed = false;
        self.checklist = [false; 3];
        self.error = false;
        self.navigate(Page::Prepare);
    }
    fn close(&mut self) {
        if let Some(d) = self.modal.cast::<HtmlDialogElement>() {
            d.close();
        }
        self.visible = false;
    }
}
impl Component for Planner {
    type Message = Msg;
    type Properties = ();
    fn create(_: &Context<Self>) -> Self {
        Self {
            input: csv::parse(csv::EXAMPLE),
            file: NodeRef::default(),
            name: String::new(),
            closed: true,
            tentative: true,
            modal: NodeRef::default(),
            overlay: None,
            visible: false,
            page: Page::Prepare,
            report: None,
            proposed: false,
            busy: None,
            error: false,
            focus_page: false,
            checklist: [false; 3],
        }
    }
    fn update(&mut self, ctx: &Context<Self>, msg: Msg) -> bool {
        match msg {
            Msg::SelectFile => {
                self.file.cast::<HtmlInputElement>().unwrap().click();
                return false;
            }
            Msg::ReadFile => {
                let control = self.file.cast::<HtmlInputElement>().unwrap();
                let Some(file) = control.files().and_then(|f| f.get(0)) else {
                    return false;
                };
                control.set_value("");
                self.busy = Some("Membaca berkas…");
                let link = ctx.link().clone();
                spawn_local(async move {
                    let parsed = if file.size() > 1_048_576. {
                        Err(csv::Invalid::file(
                            "Berkas lebih besar dari 1 MB. Pilih CSV dua kolom dengan paling banyak 400 baris data.",
                        ))
                    } else {
                        match JsFuture::from(file.text())
                            .await
                            .ok()
                            .and_then(|x| x.as_string())
                        {
                            Some(text) => csv::parse(&text),
                            None => Err(csv::Invalid::file(
                                "Berkas tidak bisa dibaca. Simpan ulang sebagai CSV UTF-8.",
                            )),
                        }
                    };
                    link.send_message(Msg::Loaded(parsed));
                });
            }
            Msg::Loaded(result) => {
                self.busy = None;
                self.input = result;
                self.reset();
            }
            Msg::Name(name) => {
                self.name = name;
                return false;
            }
            Msg::Compute(locked) => {
                let Ok(order) = &self.input else { return false };
                if self.busy.is_some() {
                    return false;
                }
                self.busy = Some(if locked {
                    "Memeriksa urutan…"
                } else {
                    "Menyusun usulan…"
                });
                self.error = false;
                let (order, closed) = (order.clone(), self.closed);
                let link = ctx.link().clone();
                spawn_local(async move {
                    let report = run(&order, closed, locked)
                        .await
                        .ok()
                        .and_then(|val| val.as_string())
                        .and_then(|s| serde_json::from_str(&s).ok());
                    link.send_message(Msg::Evaluated(report));
                });
            }
            Msg::Evaluated(result) => {
                self.busy = None;
                self.error = result.is_none();
                self.report = result.map(Rc::new);
                self.proposed = false;
                self.checklist = [false; 3];
                if !self.error {
                    self.navigate(Page::Review);
                }
            }
            Msg::Show(which) => {
                self.overlay = Some(which);
                self.visible = true;
                self.tentative = self.closed;
            }
            Msg::Close => self.close(),
            Msg::Rule(value) => self.tentative = value,
            Msg::Apply => {
                self.close();
                if self.closed != self.tentative {
                    self.closed = self.tentative;
                    self.reset();
                }
            }
            Msg::Export => {
                let (text, file) = if self.overlay == Some(Overlay::Format) {
                    (csv::EXAMPLE.to_owned(), "contoh-urutan.csv")
                } else {
                    let Some(plan) = self.chosen() else {
                        return false;
                    };
                    (
                        csv::export(&plan.order),
                        if self.proposed {
                            "urutan-usulan.csv"
                        } else {
                            "urutan-awal.csv"
                        },
                    )
                };
                download(&text, file);
                self.close();
            }
            Msg::Print => {
                self.close();
                print_draft();
            }
            Msg::Choose(yes) => {
                self.proposed = yes && self.report.as_ref().is_some_and(|r| r.proposal.is_some());
                self.navigate(Page::Draft);
            }
            Msg::Back(page) => {
                if page == Page::Prepare {
                    self.reset();
                } else {
                    self.navigate(page);
                }
            }
            Msg::Check(i) => self.checklist[i] = !self.checklist[i],
        }
        true
    }
    fn rendered(&mut self, _: &Context<Self>, _: bool) {
        if let Some(dialog) = self.modal.cast::<HtmlDialogElement>()
            && self.visible
            && !dialog.open()
        {
            let _ = dialog.show_modal();
        }
        if self.focus_page {
            self.focus_page = false;
            let window = web_sys::window().unwrap();
            if let Some(main) = window.document().unwrap().get_element_by_id("work") {
                let _ = main.unchecked_into::<web_sys::HtmlElement>().focus();
            }
            window.scroll_to_with_x_and_y(0., 0.);
        }
    }
    fn view(&self, ctx: &Context<Self>) -> Html {
        let link = ctx.link();
        let busy = self.busy.is_some();
        let fixed = self.report.as_ref().is_some_and(|r| r.proposal.is_none());
        let steps = [
            (Page::Prepare, "Siapkan rencana"),
            (
                Page::Review,
                if fixed {
                    "Periksa urutan"
                } else {
                    "Tinjau usulan"
                },
            ),
            (Page::Draft, "Lembar pengarahan"),
        ];
        let body = match (&self.page, &self.report) {
            (Page::Review, Some(r)) => {
                html! { <review::Map report={r.clone()} checked={self.checklist} on_check={link.callback(Msg::Check)} on_choose={link.callback(Msg::Choose)} on_back={link.callback(|_|Msg::Back(Page::Prepare))} /> }
            }
            (Page::Draft, Some(r)) => {
                html! { <brief::Brief initial={r.initial.clone()} chosen={self.chosen().unwrap()} proposed={self.proposed} {fixed} closed={self.closed} name={self.name.clone()} on_revise={link.callback(|_|Msg::Back(Page::Review))} on_export={link.callback(|_|Msg::Show(Overlay::Export))} on_print={link.callback(|_|Msg::Print)} on_info={link.callback(|_|Msg::Show(Overlay::Info))} /> }
            }
            _ => self.prepare(ctx),
        };
        html! {
            <div class={classes!("app", (self.page==Page::Draft).then_some("draft"))}>
                <header class="app-header"><div class="bar">
                    <strong class="brand">{"HEIJUNKA+"}</strong>
                    <nav aria-label="Tahap perencanaan">{for steps.into_iter().enumerate().map(|(i,(page,text))|{
                        let active=self.page==page;
                        let done=i < self.page as usize;
                        html!{<button class={classes!("step",active.then_some("active"),done.then_some("done"))} onclick={link.callback(move |_|Msg::Back(page))} aria-current={active.then_some("step")} disabled={!done || busy}>
                            <span>{i+1}</span><b>{text}</b></button>}
                    })}</nav>
                    <div class="tools"><button class="btn" disabled={busy} onclick={link.callback(|_|Msg::Show(Overlay::Rule))}>{"Aturan lini"}</button>
                    <button class="btn" onclick={link.callback(|_|Msg::Show(Overlay::Info))}>{"Info"}</button></div>
                </div></header>
                <main id="work" class="workspace" tabindex="-1" aria-busy={busy.to_string()}>
                    <input type="file" accept=".csv,text/csv" hidden=true ref={self.file.clone()} aria-label="Berkas urutan produksi" onchange={link.callback(|_|Msg::ReadFile)} />
                    if let Some(status)=self.busy {<div class="progress" role="status">{status}</div>}
                    if self.error {<div role="alert" class="failure">{"Perhitungan gagal. Muat ulang aplikasi lalu coba lagi. Berkas asli tidak berubah."}</div>}
                    {body}
                </main>
                {self.dialog(ctx)}
            </div>
        }
    }
}
impl Planner {
    fn chosen(&self) -> Option<Rc<engine::Plan>> {
        let review = self.report.as_ref()?;
        if self.proposed {
            review.proposal.clone()
        } else {
            Some(review.initial.clone())
        }
    }
}
