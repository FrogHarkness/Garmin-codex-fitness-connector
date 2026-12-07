"""Native desktop setup interface for the local Codex connector."""

import argparse
from datetime import date, timedelta
from queue import Empty, SimpleQueue
import threading
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

import desktop_actions as actions
from locales import LANGUAGES, default_language, translate


APP_NAME = "Personal Fitness Connector"
REGIONS = ("global", "cn")
ERROR_MESSAGES = {
    "key_missing": "key_required",
    "key_format": "invalid_key",
    "key_store": "credential_store",
    "key_rejected": "invalid_key",
    "garmin_error": "garmin_unreachable",
    "strava_error": "strava_invalid",
    "codex_error": "install_failed",
    "invalid_dates": "invalid_dates",
    "storage_error": "generic_error",
}

BODY_METRICS = {
    "weight_kg": ("weight_kg", "kg"),
    "body_fat_percent": ("body_fat_percent", "%"),
    "bmi": ("body_mass_index", ""),
    "muscle_mass_kg": ("muscle_mass_kg", "kg"),
    "bone_mass_kg": ("bone_mass_kg", "kg"),
    "body_water_percent": ("body_water_percent", "%"),
    "metabolic_age_years": ("metabolic_age_years", "years"),
    "visceral_fat_index": ("visceral_fat_index", ""),
    "physique_rating": ("physique_rating", ""),
}
VO2_SPORTS = ("generic", "running", "walking", "cycling", "rowing")


class FitnessDesktop:
    def __init__(self, root, *, initialize=True):
        self.root = root
        self.language = default_language()
        self.region = "global"
        self.key_saved = False
        self.strava = {}
        self.health = None
        self.status = ("", {})
        self.busy = False
        self.translated_widgets = []
        self.work_controls = []
        self.results = SimpleQueue()

        self.root.title(APP_NAME)
        self.root.geometry("880x570")
        self.root.minsize(720, 465)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)
        self.heading_font = font.nametofont("TkDefaultFont").copy()
        self.heading_font.configure(size=self.heading_font["size"] + 4, weight="bold")
        self.title_font = self.heading_font.copy()
        self.title_font.configure(size=self.heading_font["size"] + 6)
        style = ttk.Style(self.root)
        style.configure("Fitness.Treeview", rowheight=max(26, round(self.root.winfo_fpixels("8m"))))

        self._build_header()
        self._build_tabs()
        self.status_text = tk.StringVar(root)
        ttk.Label(root, textvariable=self.status_text, wraplength=670).grid(
            row=2, column=0, sticky="ew", padx=22, pady=(10, 15)
        )
        self._render_language()
        if initialize:
            self.root.after_idle(self._load_state)

    def _build_header(self):
        header = ttk.Frame(self.root, padding=(22, 18, 22, 15))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text=APP_NAME, font=self.title_font).grid(
            row=0, column=0, sticky="w"
        )
        self.language_select = ttk.Combobox(
            header, state="readonly", width=13, values=tuple(LANGUAGES.values())
        )
        self.language_select.grid(row=0, column=1, sticky="e", padx=(12, 0))
        self.language_select.bind("<<ComboboxSelected>>", self._change_language)

    def _build_tabs(self):
        self.tabs = ttk.Notebook(self.root)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=22)
        self.tabs.enable_traversal()
        self.connection_tab = ttk.Frame(self.tabs, padding=18)
        self.metrics_tab = ttk.Frame(self.tabs, padding=18)
        self.strava_tab = ttk.Frame(self.tabs, padding=18)
        for tab in (self.connection_tab, self.metrics_tab, self.strava_tab):
            self.tabs.add(tab)
        self._build_connection()
        self._build_metrics()
        self._build_strava()

    def _build_connection(self):
        tab = self.connection_tab
        tab.columnconfigure(0, weight=1)
        self._label(tab, "garmin_key", font=self.heading_font).grid(
            row=0, column=0, sticky="w"
        )
        self.key_text = tk.StringVar(self.root)
        self.key_status_text = tk.StringVar(self.root)
        ttk.Label(tab, textvariable=self.key_status_text).grid(
            row=1, column=0, sticky="w", pady=(8, 12)
        )

        fields = ttk.Frame(tab)
        fields.grid(row=2, column=0, sticky="ew")
        fields.columnconfigure(0, weight=1)
        self.key_entry = ttk.Entry(fields, textvariable=self.key_text, show="•")
        self.key_entry.grid(row=0, column=0, sticky="ew")
        self.key_entry.bind("<Return>", lambda _event: self._save_key())
        self.work_controls.append(self.key_entry)
        self._button(fields, "paste", self._paste_key).grid(row=0, column=1, padx=(8, 0))

        region_line = ttk.Frame(tab)
        region_line.grid(row=3, column=0, sticky="w", pady=(12, 0))
        self._label(region_line, "garmin_region").grid(row=0, column=0, sticky="w")
        self.region_select = ttk.Combobox(region_line, width=23, state="readonly")
        self.region_select.grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.region_select.bind("<<ComboboxSelected>>", self._change_region)

        buttons = ttk.Frame(tab)
        buttons.grid(row=4, column=0, sticky="w", pady=(12, 0))
        self._button(buttons, "save", self._save_key).grid(row=0, column=0, sticky="w")
        self.test_button = self._button(buttons, "test", self._test_key)
        self.test_button.grid(row=0, column=1, sticky="w", padx=8)
        self.remove_button = self._button(buttons, "remove_key", self._remove_key)
        self.remove_button.grid(row=0, column=2, sticky="w")
        self._label(tab, "key_privacy", wraplength=600).grid(
            row=5, column=0, sticky="w", pady=(9, 14)
        )

        ttk.Separator(tab).grid(row=6, column=0, sticky="ew", pady=(0, 14))
        self._label(tab, "codex_heading", font=self.heading_font).grid(
            row=7, column=0, sticky="w"
        )
        self._button(tab, "codex_start", self._install_codex).grid(
            row=8, column=0, sticky="w", pady=(8, 0)
        )

    def _build_metrics(self):
        tab = self.metrics_tab
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        fields = ttk.Frame(tab)
        fields.grid(row=0, column=0, sticky="ew")
        today = date.today()
        self.start_date = tk.StringVar(self.root, (today - timedelta(days=29)).isoformat())
        self.end_date = tk.StringVar(self.root, today.isoformat())
        for column, label, value in (
            (0, "from_date", self.start_date),
            (2, "to_date", self.end_date),
        ):
            self._label(fields, label).grid(row=0, column=column, sticky="w", padx=(0, 6))
            entry = ttk.Entry(fields, width=12, textvariable=value)
            entry.grid(row=0, column=column + 1, sticky="w", padx=(0, 14))
            entry.bind("<Return>", lambda _event: self._load_metrics())
            self.work_controls.append(entry)
        self.metrics_button = self._button(fields, "load_metrics", self._load_metrics)
        self.metrics_button.grid(row=0, column=4, sticky="w")

        self.metrics_status = tk.StringVar(self.root)
        ttk.Label(tab, textvariable=self.metrics_status, wraplength=620).grid(
            row=1, column=0, sticky="w", pady=(10, 9)
        )
        table_frame = ttk.Frame(tab)
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        self.metric_columns = ("metric_date", "metric_name", "metric_value", "metric_source")
        self.metric_table = ttk.Treeview(
            table_frame, columns=self.metric_columns, show="headings",
            selectmode="browse", style="Fitness.Treeview"
        )
        self.metric_table.grid(row=0, column=0, sticky="nsew")
        for column, width in zip(self.metric_columns, (120, 295, 140, 85)):
            self.metric_table.column(
                column, width=width, minwidth=70, stretch=column == "metric_name"
            )
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.metric_table.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.metric_table.configure(yscrollcommand=scroll.set)

    def _build_strava(self):
        tab = self.strava_tab
        tab.columnconfigure(0, weight=1)
        self._label(tab, "strava", font=self.heading_font).grid(row=0, column=0, sticky="w")
        self._label(tab, "strava_copy", wraplength=600).grid(
            row=1, column=0, sticky="w", pady=(8, 14)
        )
        self.strava_count = tk.StringVar(self.root)
        self.strava_dates = tk.StringVar(self.root)
        ttk.Label(tab, textvariable=self.strava_count, font=self.heading_font).grid(
            row=2, column=0, sticky="w"
        )
        ttk.Label(tab, textvariable=self.strava_dates).grid(
            row=3, column=0, sticky="w", pady=(2, 12)
        )
        actions_row = ttk.Frame(tab)
        actions_row.grid(row=4, column=0, sticky="w")
        self._button(actions_row, "strava_import", self._import_strava).grid(
            row=0, column=0, sticky="w"
        )
        self.clear_strava_button = self._button(
            actions_row, "strava_clear", self._clear_strava
        )
        self.clear_strava_button.grid(row=0, column=1, sticky="w", padx=(8, 0))

    def _label(self, parent, key, **options):
        widget = ttk.Label(parent, **options)
        self.translated_widgets.append((widget, key))
        return widget

    def _button(self, parent, key, command):
        widget = ttk.Button(parent, command=command)
        self.translated_widgets.append((widget, key))
        self.work_controls.append(widget)
        return widget

    def _text(self, key, **values):
        return translate(self.language, key, **values)

    def _change_language(self, _event):
        self.language = tuple(LANGUAGES)[self.language_select.current()]
        self._render_language()

    def _change_region(self, _event):
        self.region = REGIONS[self.region_select.current()]

    def _render_language(self):
        self.language_select.set(LANGUAGES[self.language])
        self.region_select.configure(values=tuple(self._text(region) for region in REGIONS))
        self.region_select.set(self._text(self.region))
        for widget, key in self.translated_widgets:
            widget.configure(text=self._text(key))
        for index, key in enumerate(("connection", "metrics", "strava")):
            self.tabs.tab(index, text=self._text(key))
        for column in self.metric_columns:
            self.metric_table.heading(column, text=self._text(column), anchor="w")
        self._set_status(*self.status)
        self._render_connection()
        self._render_metrics()
        self._render_strava()

    def _render_connection(self):
        key = "key_saved" if self.key_saved else "key_missing"
        self.key_status_text.set(self._text(key))
        self._render_controls()

    def _render_controls(self):
        for control in (*self.work_controls, self.region_select):
            control.state(["disabled"] if self.busy else ["!disabled"])
        if not self.key_saved:
            for control in (self.test_button, self.remove_button, self.metrics_button):
                control.state(["disabled"])
        if not self.strava.get("count"):
            self.clear_strava_button.state(["disabled"])

    def _render_metrics(self):
        children = self.metric_table.get_children()
        if children:
            self.metric_table.delete(*children)
        if self.health is None:
            self.metrics_status.set(self._text("metrics_hint"))
            return
        rows = _metric_rows(self.health)
        for measurement_date, label, number, unit in rows:
            value = _format_measurement(number, unit, self.language)
            self.metric_table.insert(
                "", "end", values=(measurement_date, self._text(label), value, "Garmin")
            )
        message = (
            self._text("metric_count", count=len(rows))
            if rows else self._text("no_metrics")
        )
        if any(
            self.health.get(group, {}).get("status") in {"error", "partial", "unavailable"}
            for group in ("body_composition", "vo2_max", "fitness_age")
        ):
            if rows:
                message = f"{message}. {self._text('partial_metrics')}"
            else:
                message = self._text("partial_metrics")
        self.metrics_status.set(message)

    def _render_strava(self):
        count = self.strava.get("count", 0)
        text = self._text("strava_count", count=count) if count else self._text("strava_empty")
        self.strava_count.set(text)
        start, end = self.strava.get("earliest_date"), self.strava.get("latest_date")
        self.strava_dates.set(self._text("strava_dates", start=start, end=end) if start and end else "")
        self._render_controls()

    def _set_status(self, key, values=None):
        self.status = (key, values or {})
        self.status_text.set(self._text(key, **self.status[1]) if key else "")

    def _run(self, operation, callback):
        if self.busy:
            return
        self.busy = True
        self._render_controls()
        self._set_status("busy")

        def worker():
            try:
                outcome = (True, operation())
            except actions.DesktopError as exc:
                outcome = (False, ERROR_MESSAGES.get(exc.code, "generic_error"))
            except Exception:
                # Do not expose service responses, paths, or credential material.
                outcome = (False, "generic_error")
            self.results.put(outcome)

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(60, self._receive, callback)

    def _receive(self, callback):
        try:
            success, result = self.results.get_nowait()
        except Empty:
            self.root.after(60, self._receive, callback)
            return
        self.busy = False
        self._render_controls()
        self._set_status("")
        if success:
            callback(result)
        else:
            self._set_status(result)

    def _load_state(self):
        def load():
            return actions.get_key_status(), actions.get_region(), actions.strava_status()

        def loaded(state):
            self.key_saved, region, self.strava = state
            self.region = region if region in REGIONS else "global"
            self._render_language()

        self._run(load, loaded)

    def _paste_key(self):
        try:
            content = self.root.clipboard_get()
        except tk.TclError:
            self._set_status("empty_clipboard")
            return
        self.key_text.set(content.strip())
        self.key_entry.focus_set()

    def _save_key(self):
        if self.busy:
            return
        key = self.key_text.get().strip()
        if not key:
            self._set_status("missing_input")
            return
        region = self.region
        self.key_text.set("")

        def saved(_result):
            self.key_saved = True
            self.health = None
            self._render_metrics()
            self._render_connection()
            self._set_status("save_key_ok")

        self._run(lambda: actions.save_key(key, region=region), saved)

    def _test_key(self):
        def tested(result):
            self._set_status("test_ok" if result.get("activity_found") else "test_no_activities")

        self._run(actions.test_connection, tested)

    def _remove_key(self):
        if not messagebox.askyesno(
            APP_NAME, self._text("remove_key_question"), parent=self.root
        ):
            return

        def removed(_result):
            self.key_saved = False
            self.health = None
            self._render_metrics()
            self._render_connection()
            self._set_status("remove_key_ok")

        self._run(actions.clear_key, removed)

    def _install_codex(self):
        self._run(actions.install_codex, lambda _path: self._set_status("codex_ok"))

    def _load_metrics(self):
        if self.busy:
            return
        if not self.key_saved:
            self._set_status("key_required")
            return
        start = self.start_date.get().strip()
        end = self.end_date.get().strip()
        try:
            start_day = date.fromisoformat(start)
            end_day = date.fromisoformat(end)
        except ValueError:
            self._set_status("invalid_dates")
            return
        if start != start_day.isoformat() or end != end_day.isoformat() or start_day > end_day:
            self._set_status("invalid_dates")
            return

        def loaded(health):
            self.health = health
            self._render_metrics()

        self._run(lambda: actions.show_health(start, end), loaded)

    def _import_strava(self):
        path = filedialog.askopenfilename(
            parent=self.root,
            filetypes=[(self._text("strava_file"), ("*.zip", "*.csv"))],
        )
        if not path:
            return

        def imported(result):
            self.strava = {**result, "count": result["total"]}
            self._render_strava()
            self._set_status("strava_imported", result)

        self._run(lambda: actions.import_archive(path), imported)

    def _clear_strava(self):
        if not messagebox.askyesno(
            APP_NAME, self._text("strava_clear_question"), parent=self.root
        ):
            return

        def cleared(_result):
            self.strava = {}
            self._render_strava()
            self._set_status("strava_cleared")

        self._run(actions.clear_strava, cleared)


def _metric_rows(health):
    rows = []
    for record in health.get("body_composition", {}).get("records", []):
        for field, (label, unit) in BODY_METRICS.items():
            if record.get(field) is not None:
                rows.append((record.get("date") or "", label, record[field], unit))
    for record in health.get("vo2_max", {}).get("records", []):
        sport = record.get("sport")
        if sport in VO2_SPORTS and record.get("vo2_max_ml_kg_min") is not None:
            rows.append((
                record.get("date") or "", f"vo2_max_{sport}",
                record["vo2_max_ml_kg_min"], "mL/kg/min"
            ))
    for record in health.get("fitness_age", {}).get("records", []):
        if record.get("fitness_age_years") is not None:
            rows.append((record.get("date") or "", "fitness_age", record["fitness_age_years"], "years"))
    return sorted(rows, key=lambda row: row[0], reverse=True)


def _format_measurement(number, unit, language):
    text = f"{number:.2f}".rstrip("0").rstrip(".")
    if language == "fr":
        text = text.replace(".", ",")
    if unit == "years":
        unit = translate(language, unit)
    if unit == "%" and language != "fr":
        return f"{text}%"
    return f"{text} {unit}" if unit else text


def main(argv=None):
    parser = argparse.ArgumentParser(prog=APP_NAME)
    parser.add_argument("--smoke-test", action="store_true")
    options = parser.parse_args(argv)
    root = tk.Tk()
    app = FitnessDesktop(root, initialize=not options.smoke_test)
    if options.smoke_test:
        app.health = {
            "body_composition": {
                "records": [{"date": "2026-01-01", "weight_kg": 70.5, "body_fat_percent": 15}],
            },
            "vo2_max": {
                "records": [
                    {"date": "2026-01-01", "sport": "running", "vo2_max_ml_kg_min": 45}
                ]
            },
        }
        app.strava = {"count": 1, "earliest_date": "2026-01-01", "latest_date": "2026-01-01"}
        for language in LANGUAGES:
            app.language = language
            app._render_language()
            for tab in (app.connection_tab, app.metrics_tab, app.strava_tab):
                app.tabs.select(tab)
                root.update_idletasks()
        if len(app.metric_table.get_children()) != 3:
            raise RuntimeError("Body metrics failed to render")
        root.destroy()
    else:
        root.mainloop()


if __name__ == "__main__":
    main()
