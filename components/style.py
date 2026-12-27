from pathlib import Path

import streamlit as st


GLOBAL_CSS = """
<style>
:root {
  --annraksha-green: #26734d;
  --annraksha-green-dark: #173d2b;
  --annraksha-green-light: #3d7557;
  --annraksha-green-soft: #e7f0ea;
  --annraksha-sage: #dce8df;
  --annraksha-cream: #f7f8f4;
  --annraksha-gold: #c59a43;
  --annraksha-border: #cbd5d1;
  --annraksha-text: #1f2937;
  --annraksha-secondary-text: #374151;
  --annraksha-muted: #4b5563;
  --annraksha-placeholder: #4b5563;
  --annraksha-surface: #ffffff;
  --annraksha-surface-soft: #edf3ee;
  --annraksha-focus: #26734d;
  color-scheme: light;
  --annraksha-danger: #9d3f35;
  --annraksha-warning: #8a6727;
  --annraksha-radius: 18px;
}

html, body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
}

.stApp {
  background-color: #f7f8f4;
  color: var(--annraksha-text);
}

[data-testid="stMain"] {
  background: #f7f8f4;
}

header[data-testid="stHeader"] {
  background: #f7f8f4 !important;
  border-bottom: 1px solid #e1e6e2;
}

header[data-testid="stHeader"] > div,
header[data-testid="stHeader"] [data-testid="stToolbar"] {
  background: #f7f8f4 !important;
}

[data-testid="stDecoration"] {
  background: #f7f8f4 !important;
}

[data-testid="stToolbar"] button,
[data-testid="stToolbar"] button svg,
[data-testid="stToolbar"] svg {
  color: #374151 !important;
  fill: currentColor;
  stroke: currentColor;
}

[data-testid="stStatusWidget"] {
  color: #374151;
  background: #f7f8f4;
}

.block-container {
  max-width: 1220px;
  padding: 2.15rem 1.25rem 3.25rem;
}

[data-testid="stSidebar"] {
  background-color: #f1f4ef;
  background-image: linear-gradient(180deg, #f7f8f4, #edf2ed);
  border-right: 1px solid var(--annraksha-border);
  box-shadow: 8px 0 26px rgba(31, 90, 58, .055);
}

[data-testid="stSidebar"] > div:first-child {
  padding: 1.15rem 1rem 1.5rem;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
  color: #1f2937;
}

h1, h2, h3 {
  color: #173d2b;
  letter-spacing: -0.02em;
}

h1 {
  font-size: clamp(2rem, 4vw, 3rem);
  line-height: 1.12;
}

h2 {
  font-size: 1.45rem;
}

h3 {
  font-size: 1.12rem;
}

p, label, [data-testid="stMarkdownContainer"] {
  overflow-wrap: anywhere;
}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li {
  color: #1f2937;
}

/* Streamlit captions can apply a second, translucent color to child text. */
[data-testid="stCaption"],
[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p,
[data-testid="stCaptionContainer"] span,
[data-testid="stCaption"] p,
[data-testid="stCaption"] span {
  color: var(--annraksha-muted) !important;
  opacity: 1 !important;
}

.annraksha-brand {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.3rem 0.2rem 1.15rem;
  border-bottom: 1px solid var(--annraksha-border);
  margin-bottom: 1.15rem;
}

.annraksha-brand-mark {
  width: 44px;
  height: 44px;
  flex: 0 0 44px;
  display: grid;
  place-items: center;
  border-radius: 14px;
  background: var(--annraksha-green);
  color: white;
  font-size: 1.45rem;
  box-shadow: 0 7px 18px rgba(31, 90, 58, 0.2);
}

.annraksha-brand-name {
  font-size: 1.1rem;
  font-weight: 750;
  color: var(--annraksha-green-dark);
  line-height: 1.2;
}

.annraksha-brand-tagline {
  font-size: 0.74rem;
  color: var(--annraksha-muted);
  margin-top: 0.22rem;
  line-height: 1.35;
}

[data-testid="stSidebarNav"] {
  display: none;
}

[data-testid="stPageLink-NavLink"] {
  display: flex;
  align-items: center;
  gap: 0.72rem;
  width: 100%;
  min-height: 48px;
  margin: 0.38rem 0;
  padding: 0.72rem 0.82rem;
  border: 1px solid #d7dfd9;
  border-radius: 13px;
  background: #f9faf7;
  color: var(--annraksha-text);
  font-size: 0.91rem;
  font-weight: 650;
  text-decoration: none;
  box-shadow: 0 2px 8px rgba(31, 90, 58, .035);
  transition: background-color .14s ease, border-color .14s ease,
    box-shadow .14s ease, transform .14s ease;
}

[data-testid="stPageLink-NavLink"]:hover {
  background: #ffffff;
  border-color: #b8cabd;
  box-shadow: 0 5px 14px rgba(31, 90, 58, .09);
  transform: translateY(-1px);
}

[data-testid="stPageLink-NavLink"]:focus-visible {
  outline: 3px solid rgba(61, 117, 87, .28);
  outline-offset: 2px;
}

[data-testid="stPageLink-NavLink"][aria-current="page"] {
  background: #dfeee4;
  border-color: #93b69d;
  color: var(--annraksha-green-dark);
  box-shadow: 0 6px 16px rgba(31, 90, 58, .12);
}

[data-testid="stPageLink-NavLink"] svg,
[data-testid="stPageLink-NavLink"] span {
  flex-shrink: 0;
}

.annraksha-hero {
  padding: clamp(1.35rem, 3vw, 2.35rem);
  border-radius: 22px;
  background-color: #eef5ef;
  background-image: linear-gradient(135deg, #eef5ef 0%, #f9f7ef 100%);
  border: 1px solid var(--annraksha-border);
  box-shadow: 0 12px 32px rgba(42, 72, 54, .08);
  margin-bottom: 1.35rem;
}

.annraksha-hero h1 {
  margin: 0 0 0.45rem;
  font-size: clamp(2rem, 4vw, 3.15rem);
}

.annraksha-hero p {
  max-width: 760px;
  color: var(--annraksha-muted);
  font-size: 1.02rem;
  line-height: 1.65;
}

.annraksha-page-header {
  margin: .15rem 0 1.35rem;
}

.annraksha-kicker {
  color: var(--annraksha-green-light);
  font-size: .77rem;
  font-weight: 750;
  letter-spacing: .08em;
  text-transform: uppercase;
  margin-bottom: .35rem;
}

.annraksha-page-header h1 {
  margin: 0 0 .55rem;
}

.annraksha-page-header p {
  max-width: 820px;
  color: var(--annraksha-muted);
  font-size: 1rem;
  line-height: 1.6;
  margin: 0;
}

.annraksha-glass,
.annraksha-card,
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: #ffffff;
  background: rgba(255, 255, 255, .88);
  border: 1px solid var(--annraksha-border);
  border-radius: var(--annraksha-radius);
  box-shadow: 0 8px 26px rgba(42, 72, 54, .065);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.annraksha-glass {
  padding: 1.25rem;
}

.annraksha-card {
  padding: 1.15rem 1.2rem;
  min-height: 168px;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow-wrap: anywhere;
}

.annraksha-metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  align-items: stretch;
  gap: 16px;
  width: 100%;
}

.annraksha-metric-grid .annraksha-card {
  width: 100%;
  min-width: 0;
  min-height: 168px;
  height: 100%;
}

.annraksha-row-gap {
  height: 24px;
  width: 100%;
}

.annraksha-card-label {
  color: var(--annraksha-muted);
  font-size: 0.78rem;
  font-weight: 650;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.annraksha-card-value {
  color: var(--annraksha-green-dark);
  font-size: 1.75rem;
  font-weight: 760;
  margin-top: 0.35rem;
}

.annraksha-card-detail {
  color: var(--annraksha-muted);
  font-size: 0.84rem;
  margin-top: 0.25rem;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.annraksha-chip {
  display: inline-block;
  padding: 0.45rem 0.75rem;
  margin: 0.18rem;
  border: 1px solid #cbd9cf;
  border-radius: 999px;
  background: var(--annraksha-green-soft);
  color: var(--annraksha-green-dark);
  font-size: 0.84rem;
  font-weight: 650;
}

.annraksha-status {
  display: inline-flex;
  align-items: center;
  gap: .42rem;
  padding: .45rem .72rem;
  border-radius: 999px;
  background: var(--annraksha-green-soft);
  border: 1px solid #bed0c3;
  color: var(--annraksha-green-dark);
  font-size: .82rem;
  font-weight: 700;
}

.annraksha-status-warning {
  background: #fff7df;
  border-color: #ead99e;
  color: var(--annraksha-warning);
}

.annraksha-status-danger {
  background: #fff0ee;
  border-color: #ecc0ba;
  color: var(--annraksha-danger);
}

.annraksha-section-card {
  padding: 1.25rem;
  margin: .6rem 0 1.15rem;
  background: #ffffff;
  background: rgba(255, 255, 255, .9);
  border: 1px solid var(--annraksha-border);
  border-radius: var(--annraksha-radius);
  box-shadow: 0 7px 22px rgba(42, 72, 54, .055);
}

.annraksha-demo {
  border: 1px solid #e5d49e;
  border-radius: 12px;
  background: #fff8df;
  color: #665426;
  padding: 0.85rem 1rem;
  margin: 0.75rem 0 1rem;
}

.annraksha-empty {
  border: 1px dashed #b7c7bc;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.65);
  padding: 2.1rem;
  text-align: center;
  color: var(--annraksha-muted);
}

.annraksha-data-note {
  padding: .8rem 1rem;
  border-left: 4px solid var(--annraksha-gold);
  border-radius: 8px;
  background: #fffaf0;
  color: #665426;
  line-height: 1.5;
}

/* Explicit button surfaces and nested Markdown labels. */
[data-testid="stButton"] > button,
[data-testid="stFormSubmitButton"] > button {
  --button-bg: var(--annraksha-surface);
  --button-fg: var(--annraksha-green-dark);
  --button-border: var(--annraksha-green);
  min-height: 46px;
  border-radius: 12px;
  background: var(--button-bg) !important;
  color: var(--button-fg) !important;
  border-color: var(--button-border) !important;
  font-weight: 650;
}

:is([data-testid="stButton"], [data-testid="stFormSubmitButton"]) > button
:is(p, span, svg, [data-testid="stMarkdownContainer"]) {
  color: var(--button-fg) !important;
}

:is([data-testid="stButton"], [data-testid="stFormSubmitButton"]) > button
  :is(p, span) {
  opacity: 1;
}

:is([data-testid="stButton"], [data-testid="stFormSubmitButton"]) > button:is(
  [kind="primary"], [kind="primaryFormSubmit"],
  [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"]
) {
  --button-bg: var(--annraksha-green);
  --button-fg: #ffffff;
}

:is([data-testid="stButton"], [data-testid="stFormSubmitButton"]) > button:not(:disabled):hover {
  --button-bg: var(--annraksha-green-soft);
  --button-border: var(--annraksha-green-dark);
}

:is([data-testid="stButton"], [data-testid="stFormSubmitButton"]) > button:is(
  [kind="primary"], [kind="primaryFormSubmit"],
  [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"]
):not(:disabled):hover {
  --button-bg: var(--annraksha-green-dark);
  --button-fg: #ffffff;
}

:is([data-testid="stButton"], [data-testid="stFormSubmitButton"]) > button:disabled {
  --button-bg: #e5e7eb;
  --button-fg: #4b5563;
  --button-border: #9ca3af;
  opacity: 1;
}

:is([data-testid="stButton"], [data-testid="stFormSubmitButton"]) > button:focus-visible,
[data-testid="stExpander"] summary:focus-visible,
[data-testid="stTabs"] [role="tab"]:focus-visible,
[data-baseweb="popover"] [role="option"]:focus-visible {
  outline: 2px solid var(--annraksha-focus) !important;
  outline-offset: 3px;
}

[data-testid="stDataFrame"] {
  border: 1px solid var(--annraksha-border);
  border-radius: 12px;
  overflow: hidden;
}

[data-testid="stHorizontalBlock"] {
  gap: .75rem;
}

[data-testid="stVerticalBlockBorderWrapper"] {
  padding: 1rem;
  margin: .35rem 0 .8rem;
}

div[data-testid="stForm"] {
  border: 0;
  padding: 0;
}

div[data-testid="stFileUploader"] {
  border-radius: 14px;
}

div[data-testid="stFileUploader"] > section {
  background: #ffffff;
  border: 1px dashed #9db9a5;
  border-radius: 14px;
}

div[data-testid="stTextArea"] textarea,
div[data-testid="stTextInput"] input,
div[data-testid="stSelectbox"] > div > div,
div[data-testid="stMultiSelect"] > div > div {
  border-radius: 11px;
  background: #ffffff;
  border: 1px solid #cbd5d1;
  color: #1f2937;
}

div[data-testid="stTextArea"] textarea::placeholder,
div[data-testid="stTextInput"] input::placeholder {
  color: var(--annraksha-placeholder) !important;
  opacity: 1;
}

div[data-testid="stTextArea"] textarea:focus,
div[data-testid="stTextInput"] input:focus,
div[data-testid="stSelectbox"] > div > div:focus-within,
div[data-testid="stMultiSelect"] > div > div:focus-within {
  border-color: #26734d;
  box-shadow: 0 0 0 2px rgba(38, 115, 77, .16);
}

div[data-testid="stTextArea"] label,
div[data-testid="stTextInput"] label,
div[data-testid="stSelectbox"] label,
div[data-testid="stMultiSelect"] label,
div[data-testid="stFileUploader"] label,
div[data-testid="stCheckbox"] label,
div[data-testid="stRadio"] label {
  color: #374151 !important;
  font-weight: 600;
}

div[data-testid="stTextArea"] [data-testid="stWidgetLabel"],
div[data-testid="stTextInput"] [data-testid="stWidgetLabel"],
div[data-testid="stSelectbox"] [data-testid="stWidgetLabel"],
div[data-testid="stMultiSelect"] [data-testid="stWidgetLabel"],
div[data-testid="stFileUploader"] [data-testid="stWidgetLabel"] {
  color: #374151;
}

div[data-testid="stTextArea"] [data-testid="stWidgetLabel"] p,
div[data-testid="stTextInput"] [data-testid="stWidgetLabel"] p,
div[data-testid="stSelectbox"] [data-testid="stWidgetLabel"] p,
div[data-testid="stMultiSelect"] [data-testid="stWidgetLabel"] p,
div[data-testid="stFileUploader"] [data-testid="stWidgetLabel"] p {
  color: #374151;
}

div[data-testid="stFileUploader"] > section {
  color: #374151;
}

div[data-testid="stFileUploader"] button {
  background: #ffffff;
  color: #374151;
  border: 1px solid #cbd5d1;
}

div[data-testid="stFileUploader"] button:hover {
  background: #edf4ef;
  border-color: #26734d;
  color: #173d2b;
}

div[data-testid="stCheckbox"] span,
div[data-testid="stRadio"] span {
  color: #374151;
}

div[data-testid="stCheckbox"] input,
div[data-testid="stRadio"] input {
  accent-color: #26734d;
}

/* Dropdown values, placeholders, option menus and selected tags. */
:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [data-baseweb="select"] {
  color: var(--annraksha-text) !important;
}

:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [data-baseweb="select"] > div {
  background: var(--annraksha-surface) !important;
  color: var(--annraksha-text) !important;
}

:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) [data-baseweb="select"]
:is([role="combobox"], input, span, svg) {
  color: var(--annraksha-text) !important;
  opacity: 1;
}

:is([data-testid="stSelectbox"], [data-testid="stMultiSelect"]) input::placeholder {
  color: var(--annraksha-placeholder) !important;
  opacity: 1 !important;
}

[data-baseweb="popover"] [role="listbox"],
[data-baseweb="menu"] [role="listbox"],
[data-baseweb="popover"] [role="option"],
[data-baseweb="menu"] [role="option"] {
  background: var(--annraksha-surface) !important;
  color: var(--annraksha-text) !important;
}

:is([data-baseweb="popover"], [data-baseweb="menu"]) [role="option"] :is(div, span, p, svg) {
  color: inherit !important;
}

:is([data-baseweb="popover"], [data-baseweb="menu"]) [role="option"]:hover,
:is([data-baseweb="popover"], [data-baseweb="menu"]) [role="option"][aria-selected="true"] {
  background: var(--annraksha-green-soft) !important;
  color: var(--annraksha-green-dark) !important;
}

[data-testid="stMultiSelect"] [data-baseweb="tag"] {
  background: var(--annraksha-green-soft) !important;
  color: var(--annraksha-green-dark) !important;
  border: 1px solid var(--annraksha-border);
}

[data-testid="stMultiSelect"] [data-baseweb="tag"] :is(span, svg) {
  color: var(--annraksha-green-dark) !important;
}

/* Report accordion headers were inheriting a dark native theme background. */
[data-testid="stExpander"] details {
  background: var(--annraksha-surface) !important;
  color: var(--annraksha-text) !important;
  border: 1px solid var(--annraksha-border) !important;
  border-radius: 12px;
}

[data-testid="stExpander"] details > summary {
  background: var(--annraksha-surface-soft) !important;
  color: var(--annraksha-green-dark) !important;
  border-radius: 11px;
  min-height: 44px;
}

[data-testid="stExpander"] details[open] > summary {
  background: var(--annraksha-green-soft) !important;
  border-bottom: 1px solid var(--annraksha-border);
  border-radius: 11px 11px 0 0;
}

[data-testid="stExpander"] details > summary:hover {
  background: #dce8df !important;
}

[data-testid="stExpander"] details > summary :is(p, span, svg, [data-testid="stMarkdownContainer"]) {
  color: var(--annraksha-green-dark) !important;
  opacity: 1;
}

/* Light status panels retain visible text and differentiated status tones. */
[data-testid="stAlert"] {
  --alert-bg: #edf3ee;
  --alert-fg: #173d2b;
  --alert-border: #b8cfc0;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) {
  --alert-bg: #eaf1fb;
  --alert-fg: #1e3a5f;
  --alert-border: #b7cbe4;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) {
  --alert-bg: #e7f0ea;
  --alert-fg: #173d2b;
  --alert-border: #b8cfc0;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) {
  --alert-bg: #fff5d9;
  --alert-fg: #66470f;
  --alert-border: #dfc983;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentError"]) {
  --alert-bg: #fff0ee;
  --alert-fg: #842b25;
  --alert-border: #e4b1aa;
}

[data-testid="stAlert"] [data-baseweb="notification"],
[data-testid="stAlert"] [data-testid="stAlertContainer"],
[data-testid="stAlert"] > div {
  background: var(--alert-bg) !important;
  color: var(--alert-fg) !important;
  border-color: var(--alert-border) !important;
  border-radius: 10px;
}

[data-testid="stAlert"] :is(p, li, span, svg, a, strong, [data-testid="stMarkdownContainer"]) {
  color: var(--alert-fg) !important;
  opacity: 1;
}

[data-testid="stAlert"] [data-baseweb="notification"] {
  border: 1px solid var(--alert-border) !important;
}

/* Keep report tab labels and navigation buttons readable. */
[data-testid="stTabs"] [role="tab"] {
  color: var(--annraksha-secondary-text) !important;
}
[data-testid="stTabs"] [role="tab"] :is(p, span, svg) {
  color: inherit !important;
  opacity: 1;
}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {
  color: var(--annraksha-green-dark) !important;
  font-weight: 700;
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
  background: var(--annraksha-green) !important;
}

[data-testid="stPageLink-NavLink"] :is(p, span, svg) {
  color: var(--annraksha-green-dark) !important;
  opacity: 1;
}
[data-testid="stFileUploader"] :is(small, [data-testid="stFileUploaderDropzoneInstructions"]) {
  color: var(--annraksha-muted) !important;
  opacity: 1;
}
[data-testid="stFileUploader"] button :is(p, span, svg) {
  color: var(--annraksha-secondary-text) !important;
}
[data-testid="stFileUploader"] button:disabled {
  background: #e5e7eb;
  color: #4b5563;
  opacity: 1;
}

[data-testid="stDataFrame"] {
  background: #ffffff;
  color: #1f2937;
  --gdg-bg-cell: #ffffff;
  --gdg-bg-header: #f3f5ef;
  --gdg-bg-header-has-focus: #e7f0ea;
  --gdg-bg-header-hover: #edf4ef;
  --gdg-text-dark: #1f2937;
  --gdg-text-medium: #374151;
  --gdg-text-light: #6b7280;
  --gdg-border-color: #cbd5d1;
  --gdg-accent-color: #26734d;
  --gdg-accent-light: #e7f0ea;
  --gdg-accent-fg: #ffffff;
  --gdg-bg-bubble: #f7f8f4;
}

[data-testid="stDataFrame"] [role="columnheader"],
[data-testid="stDataFrame"] [role="gridcell"] {
  color: #1f2937;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    scroll-behavior: auto !important;
    transition-duration: .01ms !important;
  }
}

@media (max-width: 900px) {
  [data-testid="stHorizontalBlock"] {
    flex-wrap: wrap;
  }

  [data-testid="stHorizontalBlock"] > div {
    min-width: 240px;
  }

  .annraksha-metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .annraksha-hero {
    padding: 1.35rem;
  }

  .block-container {
    padding: 1.15rem .85rem 2.5rem;
  }

  [data-testid="stSidebar"] {
    max-width: 82vw;
  }

  [data-testid="stHorizontalBlock"] > div {
    min-width: 100%;
  }

  .annraksha-metric-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .annraksha-brand {
    margin-bottom: .9rem;
  }

  .annraksha-page-header p,
  .annraksha-hero p {
    font-size: .95rem;
  }

  .annraksha-card,
  .annraksha-glass,
  .annraksha-section-card {
    padding: 1rem;
  }

  [data-testid="stDataFrame"] {
    overflow-x: auto;
  }
}
</style>
"""


def apply_global_styles() -> None:
    glass_css = (Path(__file__).resolve().parents[1] / "assets" / "glass.css").read_text(encoding="utf-8")
    st.markdown(GLOBAL_CSS + "\n<style>" + glass_css + "</style>", unsafe_allow_html=True)
