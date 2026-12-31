from datetime import datetime
import math
import pandas as pd
import streamlit as st

STATUS_OPTIONS = [
    "Πλύσιμο",
    "Φύλαξη",
    "Πλύσιμο & Φύλαξη",
    "Έτοιμο",
    "Παραδόθηκε",
]

PAGE_SIZE = 30


def inject_imatio_styles():
  st.markdown(
      """
      <style id="imatio-pill-styles">
          .stButton > button {
              background-color: #36456b !important;
              color: #ffffff !important;
              border-radius: 7px !important;
              border: none !important;
              font-weight: 500 !important;
              height: 36px !important;
              min-height: 36px !important;
              padding: 0 12px !important;
              font-size: 12px !important;
          }
          .stButton > button:hover {
              background-color: #28334f !important;
          }
          div[data-testid="stExpander"] {
              margin-bottom: 5px !important;
          }
          div[data-testid="stExpander"] summary {
              display: flex !important;
              align-items: center !important;
              flex-wrap: wrap !important;
              gap: 5px !important;
              padding-top: 7px !important;
              padding-bottom: 7px !important;
          }
          div[data-testid="stExpander"] summary [data-testid="stMarkdownContainer"] p {
              display: flex !important;
              align-items: center !important;
              flex-wrap: wrap !important;
              gap: 5px !important;
              line-height: 1.4 !important;
              margin: 0 !important;
          }
          div[data-testid="stExpander"] summary code,
          div[data-testid="stExpander"] summary span code,
          div[data-testid="stExpander"] summary [data-testid="stMarkdownContainer"] code {
              background: #3b4663 !important;
              background-color: #3b4663 !important;
              color: #f8fafc !important;
              border: 1px solid #93c5fd !important;
              border-radius: 999px !important;
              padding: 2px 8px !important;
              margin: 0 !important;
              font-family: inherit !important;
              font-size: 12px !important;
              font-weight: 600 !important;
              white-space: nowrap !important;
          }
      </style>
      """,
      unsafe_allow_html=True,
  )


try:
  inject_imatio_styles()
except Exception:
  pass


def _clean_pill_text(val):
  return str(val).replace("`", "").strip()


def _price_pill(price_val):
  clean_p = _clean_pill_text(price_val)
  try:
    is_zero = float(price_val) == 0.0
  except Exception:
    is_zero = clean_p in ("0", "0.0", "0.00")
  if is_zero:
    return f"`🔴 Τιμή: {clean_p}€`"
  return f"`Τιμή: {clean_p}€`"


def _parse_dim_safe(val):
  if val is None or (isinstance(val, float) and pd.isna(val)):
    return 0.0
  s = str(val).strip().replace(",", ".")
  if not s:
    return 0.0
  try:
    return float(s)
  except Exception:
    return 0.0


def _get_cached_headers(ws, sheet_key):
  cache = st.session_state.setdefault("ws_headers_cache", {})
  if sheet_key not in cache or not cache[sheet_key]:
    cache[sheet_key] = [str(c).strip() for c in ws.row_values(1)]
  return cache[sheet_key]


def _invalidate_headers_cache(sheet_key):
  cache = st.session_state.get("ws_headers_cache", {})
  cache.pop(sheet_key, None)


def _get_page_slice(df, page_size=PAGE_SIZE, key_prefix="", page_override=None):
  total = len(df)
  total_pages = max(1, math.ceil(total / page_size))
  page_key = f"{key_prefix}_page"

  current_page = int(
      page_override
      if page_override is not None
      else st.session_state.get(page_key, 1)
  )
  current_page = max(1, min(current_page, total_pages))
  st.session_state[page_key] = current_page

  start_idx = (current_page - 1) * page_size
  end_idx = min(start_idx + page_size, total)
  return df.iloc[start_idx:end_idx], total, total_pages, start_idx, end_idx


def _render_page_select(total_pages, key_prefix=""):
  page_key = f"{key_prefix}_page"
  sel_key = f"{key_prefix}_sel"
  current_page = int(st.session_state.get(page_key, 1))
  current_page = max(1, min(current_page, total_pages))
  pages = list(range(1, total_pages + 1))
  selected_page = st.selectbox(
      "Σελίδα",
      options=pages,
      index=current_page - 1,
      key=sel_key,
  )
  st.session_state[page_key] = int(selected_page)
  return int(selected_page)


def _render_page_counter(total, start_idx, end_idx):
  st.markdown(
      f"<div style='padding-top:30px;font-size:14px;font-weight:600;white-space:nowrap;'>"
      f"{total} εγγρ. · {start_idx + 1}–{end_idx}</div>",
      unsafe_allow_html=True,
  )


def _build_price_m2_map(df_items):
  price_map = {}
  if df_items is None or df_items.empty:
    return price_map

  df_it = df_items.copy()
  df_it.columns = [str(c).strip() for c in df_it.columns]

  name_col = next(
      (c for c in ["ItName", "Name", "ItemName"] if c in df_it.columns),
      None,
  )
  if not name_col:
    return price_map

  price_col = next(
      (
          c
          for c in [
              "Price m2",
              "PriceM2",
              "Price_m2",
              "Price per m2",
              "Τιμή m2",
              "Τιμή/τ.μ.",
          ]
          if c in df_it.columns
      ),
      None,
  )
  if not price_col and len(df_it.columns) >= 4:
    price_col = df_it.columns[3]

  if not price_col:
    return price_map

  for _, r in df_it.iterrows():
    it_name = str(r.get(name_col, "")).strip()
    if it_name:
      price_map[it_name.lower()] = parse_price_safe(r.get(price_col, 0.0))
  return price_map


def _get_row_price_m2(row, default_pm2):
  for col in ("Price m2", "Price_m2", "PriceM2", "UnitPrice", "PricePerSqm"):
    if col in row and pd.notnull(row[col]) and str(row[col]).strip() != "":
      val = parse_price_safe(row[col])
      if val > 0:
        return val
  return float(default_pm2)


def _save_xalia_row(
    ws,
    sheet_row,
    new_len,
    new_hei,
    m2_val,
    new_pm2,
    new_place,
    new_price,
    new_st,
    is_delivered_tab=False,
):
  cols = _get_cached_headers(ws, "TrXalia")
  col_map = {c.lower(): i + 1 for i, c in enumerate(cols)}

  if "length" in col_map:
    ws.update_cell(sheet_row, col_map["length"], new_len)
  if "height" in col_map:
    ws.update_cell(sheet_row, col_map["height"], new_hei)
  if "m2" in col_map:
    ws.update_cell(sheet_row, col_map["m2"], m2_val)

  pm2_col_idx = (
      col_map.get("price m2")
      or col_map.get("price_m2")
      or col_map.get("pricem2")
      or col_map.get("unitprice")
  )
  if pm2_col_idx:
    ws.update_cell(sheet_row, pm2_col_idx, float(new_pm2))

  place_col_idx = col_map.get("place") or col_map.get("shelf")
  if place_col_idx:
    ws.update_cell(sheet_row, place_col_idx, new_place)

  if "totalprice" in col_map:
    ws.update_cell(sheet_row, col_map["totalprice"], float(new_price))

  if "status" in col_map:
    ws.update_cell(sheet_row, col_map["status"], new_st)
    if "dateout" in col_map:
      if not is_delivered_tab and new_st == "Παραδόθηκε":
        ws.update_cell(
            sheet_row,
            col_map["dateout"],
            datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
      elif is_delivered_tab and new_st != "Παραδόθηκε":
        ws.update_cell(sheet_row, col_map["dateout"], "")


def _build_xalia_active_label(
    tr_id,
    c_name,
    phone_show,
    code_val,
    place_val,
    price_val,
    status_val,
    item_name,
):
  is_etoimo = str(status_val).strip().lower() == "έτοιμο"
  prefix = "🔵" if is_etoimo else "📌"
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Barcode: {_clean_pill_text(code_val)}`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  pills.append(_price_pill(price_val))
  pills.append(f"`Κατάσταση: {_clean_pill_text(status_val)}`")
  return f"{prefix} " + " ".join(pills)


def _build_xalia_delivered_label(
    tr_id, c_name, phone_show, code_val, price_val, date_out, item_name
):
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Barcode: {_clean_pill_text(code_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  pills.append(_price_pill(price_val))
  pills.append("`Κατάσταση: Παραδόθηκε`")
  pills.append(f"`Παράδοση: {_clean_pill_text(date_out)}`")
  return "✅ " + " ".join(pills)


def _build_items_active_label(
    tr_id, c_name, phone_show, place_val, price_val, status_val, item_name
):
  is_etoimo = str(status_val).strip().lower() == "έτοιμο"
  prefix = "🔵" if is_etoimo else "📌"
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  pills.append(_price_pill(price_val))
  pills.append(f"`Κατάσταση: {_clean_pill_text(status_val)}`")
  return f"{prefix} " + " ".join(pills)


def _build_items_delivered_label(
    tr_id, c_name, phone_show, place_val, price_val, date_out, item_name
):
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  pills.append(_price_pill(price_val))
  pills.append("`Κατάσταση: Παραδόθηκε`")
  pills.append(f"`Παράδοση: {_clean_pill_text(date_out)}`")
  return "✅ " + " ".join(pills)


def parse_price_safe(val):
  if pd.isna(val) or val == "" or val is None:
    return 0.0
  if isinstance(val, (int, float)):
    return float(val)
  s_val = str(val).strip().replace("€", "").replace(" ", "")
  if not s_val:
    return 0.0
  s_val = (
      s_val.replace(".", "").replace(",", ".")
      if "," in s_val and "." in s_val
      else s_val.replace(",", ".")
  )
  try:
    return float(s_val)
  except Exception:
    return 0.0


def _sync_xalia_calc(len_key, hei_key, pm2_key, prc_key, m2_view_key):
  l_val = _parse_dim_safe(st.session_state.get(len_key, 0.0))
  h_val = _parse_dim_safe(st.session_state.get(hei_key, 0.0))
  pm2_val = parse_price_safe(st.session_state.get(pm2_key, 0.0))

  m2_val = round(l_val * h_val, 2)
  st.session_state[m2_view_key] = f"{m2_val:.2f}"

  if l_val > 0 and h_val > 0 and pm2_val > 0:
    st.session_state[prc_key] = round(m2_val * pm2_val, 2)


def _render_xalia_dims_and_price_inputs(
    row,
    place_val,
    price_val,
    init_price_m2,
    key_prefix,
    tr_id,
):
  len_key = f"{key_prefix}len_{tr_id}"
  hei_key = f"{key_prefix}hei_{tr_id}"
  pm2_key = f"{key_prefix}pm2_{tr_id}"
  prc_key = f"{key_prefix}prc_{tr_id}"
  m2_view_key = f"{key_prefix}m2_view_{tr_id}"

  init_len = _parse_dim_safe(row.get("Length", ""))
  init_hei = _parse_dim_safe(row.get("Height", ""))
  init_m2 = round(init_len * init_hei, 2)

  if len_key not in st.session_state:
    st.session_state[len_key] = init_len
  if hei_key not in st.session_state:
    st.session_state[hei_key] = init_hei
  if pm2_key not in st.session_state:
    st.session_state[pm2_key] = float(init_price_m2)
  if prc_key not in st.session_state:
    st.session_state[prc_key] = float(price_val)
  if m2_view_key not in st.session_state:
    st.session_state[m2_view_key] = f"{init_m2:.2f}"

  cb_kwargs = dict(
      on_change=_sync_xalia_calc,
      args=(len_key, hei_key, pm2_key, prc_key, m2_view_key),
  )

  c_len, c_hei, c_m2, c_pm2, c_prc = st.columns([1, 1, 0.9, 1, 1.1])
  with c_len:
    new_len = st.number_input(
        "Μήκος (m)",
        min_value=0.0,
        step=0.05,
        format="%.2f",
        key=len_key,
        **cb_kwargs,
    )
  with c_hei:
    new_hei = st.number_input(
        "Ύψος (m)",
        min_value=0.0,
        step=0.05,
        format="%.2f",
        key=hei_key,
        **cb_kwargs,
    )
  with c_m2:
    st.text_input("Σύνολο m²", disabled=True, key=m2_view_key)
  with c_pm2:
    new_pm2 = st.number_input(
        "Τιμή / m² (€)",
        min_value=0.0,
        step=0.5,
        format="%.2f",
        key=pm2_key,
        **cb_kwargs,
    )
  with c_prc:
    new_price = st.number_input(
        "Τιμή (€)", min_value=0.0, step=0.5, format="%.2f", key=prc_key
    )

  m2_after = round(float(new_len) * float(new_hei), 2)
  expected_view = f"{m2_after:.2f}"
  if st.session_state.get(m2_view_key) != expected_view:
    st.session_state[m2_view_key] = expected_view

  col_plc, col_st = st.columns([1.3, 1])
  with col_plc:
    new_place = st.text_input(
        "Θέση", value=str(place_val), key=f"{key_prefix}plc_{tr_id}"
    )
  with col_st:
    curr_st = row.get("Status", STATUS_OPTIONS[0])
    new_st = st.selectbox(
        "Κατάσταση",
        STATUS_OPTIONS,
        index=STATUS_OPTIONS.index(curr_st)
        if curr_st in STATUS_OPTIONS
        else 0,
        key=f"{key_prefix}st_x_{tr_id}",
    )

  return str(new_len), str(new_hei), m2_after, new_pm2, new_place, new_price, new_st


def _build_cust_phone_map(df_customers):
  cust_phone_map = {}
  if df_customers is None or df_customers.empty:
    return cust_phone_map
  df_cust_copy = df_customers.copy()
  df_cust_copy.columns = [str(c).strip() for c in df_cust_copy.columns]
  c_name_col = next(
      (c for c in ["CuName", "Name", "CustomerName"] if c in df_cust_copy.columns),
      None,
  )
  if not c_name_col:
    return cust_phone_map

  for _, c_row in df_cust_copy.iterrows():
    cust_name = str(c_row[c_name_col]).strip()
    phones = []
    for p_col in ["CuMobile", "CuPhone", "Mobile", "Phone", "TEL", "Τηλέφωνο"]:
      if p_col in df_cust_copy.columns and pd.notnull(c_row[p_col]):
        clean_p = (
            str(c_row[p_col])
            .replace(" ", "")
            .replace("-", "")
            .replace("+", "")
            .replace("(", "")
            .replace(")", "")
            .strip()
        )
        if clean_p:
          phones.append(clean_p)
    cust_phone_map[cust_name] = " ".join(phones)
  return cust_phone_map


def render_edit_xalia_tab(df_xalia, df_customers, df_items, get_worksheet_fn):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button("🏠 ΑΡΧΙΚΗ", key="back_home_xalia", use_container_width=True):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_xalia.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Χαλιά.")
    return

  price_m2_map = _build_price_m2_map(df_items)

  df_active = df_xalia[
      df_xalia["Status"].astype(str).str.strip().str.lower() != "παραδόθηκε"
  ].copy()

  if df_items is not None and not df_items.empty:
    df_items_copy = df_items.copy()
    df_items_copy.columns = [str(c).strip() for c in df_items_copy.columns]
    col_name_key = next(
        (ik for ik in ["ItName", "Name", "ItemName"] if ik in df_items_copy.columns),
        None,
    )
    col_cat_key = next(
        (
            ck
            for ck in ["Category", "CAT", "CategoryName"]
            if ck in df_items_copy.columns
        ),
        None,
    )

    if col_name_key and col_cat_key:
      xalia_items_list = (
          df_items_copy[
              df_items_copy[col_cat_key].astype(str).str.strip().str.lower()
              == "χαλιά"
          ][col_name_key]
          .dropna()
          .astype(str)
          .str.strip()
          .tolist()
      )
      if xalia_items_list:
        df_active = df_active[
            df_active["ItName"].astype(str).str.strip().isin(xalia_items_list)
        ]

  if df_active.empty:
    st.success("🎉 Δεν υπάρχουν εκκρεμότητες στα χαλιά!")
    return

  cust_phone_map = _build_cust_phone_map(df_customers)

  search_options = ["-- Όλοι οι Πελάτες --"]
  unique_customers = set()
  for _, row in df_active.iterrows():
    c_name = str(row.get("CustomerName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "").strip()
    if c_name:
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      unique_customers.add(display_str)
  search_options.extend(sorted(list(unique_customers)))

  search_selection = st.selectbox(
      "🔎 Αναζήτηση Πελάτη (Πληκτρολογήστε όνομα ή τηλέφωνο):",
      options=search_options,
      index=0,
      key="search_xalia_selectbox",
  )

  date_col_candidates = [
      "DateIn",
      "Date",
      "CreatedAt",
      "DateCreated",
      "Imerominia",
      "Ημερομηνία Παραλαβής",
      "Ημερομηνία",
  ]
  date_col = next(
      (c for c in date_col_candidates if c in df_active.columns), None
  )

  available_statuses = (
      sorted(
          df_active["Status"]
          .dropna()
          .astype(str)
          .str.strip()
          .replace("", pd.NA)
          .dropna()
          .unique()
          .tolist()
      )
      if "Status" in df_active.columns
      else []
  )

  col_f1, col_f2, col_f3, col_f4, col_f5 = st.columns(
      [1.05, 1.15, 1.15, 0.85, 1.55]
  )
  with col_f1:
    price_filter = st.selectbox(
        "💶 Τιμή", ["Όλες", "Τιμή 0€", "Τιμή > 0€"], index=0, key="flt_price_xalia"
    )
  with col_f2:
    date_filter = st.selectbox(
        "📅 Ημερομηνία Παραλαβής",
        ["Όλες", "Σημερινή"],
        index=0,
        key="flt_date_xalia",
    )
  with col_f3:
    status_filter = st.selectbox(
        "📌 Κατάσταση",
        ["Όλες"] + available_statuses,
        index=0,
        key="flt_status_xalia",
    )

  df_filtered = df_active.copy()

  if search_selection != "-- Όλοι οι Πελάτες --":
    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection
    df_filtered = df_filtered[df_filtered.apply(match_selected, axis=1)]

  if price_filter != "Όλες" and not df_filtered.empty:
    prices_series = df_filtered.get(
        "TotalPrice", pd.Series(0.0, index=df_filtered.index)
    ).apply(parse_price_safe)
    if price_filter == "Τιμή 0€":
      df_filtered = df_filtered[prices_series == 0.0]
    elif price_filter == "Τιμή > 0€":
      df_filtered = df_filtered[prices_series > 0.0]

  if date_filter == "Σημερινή" and not df_filtered.empty:
    if date_col:
      today_iso = datetime.now().strftime("%Y-%m-%d")
      today_gr = datetime.now().strftime("%d/%m/%Y")
      today_gr_short = today_gr
      try:
        today_gr_short = datetime.now().strftime("%#d/%#m/%Y")
      except Exception:
        pass
      col_as_str = df_filtered[date_col].astype(str)
      mask_today = (
          col_as_str.str.contains(today_iso, case=False, na=False)
          | col_as_str.str.contains(today_gr, case=False, na=False)
          | col_as_str.str.contains(today_gr_short, case=False, na=False)
      )
      df_filtered = df_filtered[mask_today]
    else:
      st.warning("⚠️ Δεν βρέθηκε στήλη ημερομηνίας παραλαβής στον πίνακα `TrXalia`.")

  if (
      status_filter != "Όλες"
      and not df_filtered.empty
      and "Status" in df_filtered.columns
  ):
    df_filtered = df_filtered[
        df_filtered["Status"].astype(str).str.strip() == status_filter
    ]

  if df_filtered.empty:
    st.warning("⚠️ Δεν βρέθηκαν ενεργές εγγραφές με τα επιλεγμένα φίλτρα.")
    return

  total_pages = max(1, math.ceil(len(df_filtered) / PAGE_SIZE))
  with col_f4:
    selected_page = _render_page_select(total_pages, key_prefix="edit_xalia")

  df_page, total, _, start_idx, end_idx = _get_page_slice(
      df_filtered,
      page_size=PAGE_SIZE,
      key_prefix="edit_xalia",
      page_override=selected_page,
  )
  with col_f5:
    _render_page_counter(total, start_idx, end_idx)

  ws = get_worksheet_fn("TrXalia")

  for idx, row in df_page.iterrows():
    tr_id = str(row["TransactionID"])
    c_name = row.get("CustomerName", "Άγνωστος")
    code_val = str(row.get("Code", "-"))
    place_val = row.get("Place", row.get("Shelf", "-"))
    status_val = row.get("Status", "-")
    item_name = str(row.get("ItName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "-")

    price_val = parse_price_safe(row.get("TotalPrice", 0.0))
    default_pm2 = price_m2_map.get(item_name.lower(), 0.0)
    init_pm2 = _get_row_price_m2(row, default_pm2)

    expander_label = _build_xalia_active_label(
        tr_id,
        c_name,
        phone_show,
        code_val,
        place_val,
        price_val,
        status_val,
        item_name,
    )

    with st.expander(expander_label):
      new_len, new_hei, m2_val, new_pm2, new_place, new_price, new_st = (
          _render_xalia_dims_and_price_inputs(
              row=row,
              place_val=place_val,
              price_val=price_val,
              init_price_m2=init_pm2,
              key_prefix="",
              tr_id=tr_id,
          )
      )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_x_{tr_id}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2

          _save_xalia_row(
              ws=ws,
              sheet_row=sheet_row,
              new_len=new_len,
              new_hei=new_hei,
              m2_val=m2_val,
              new_pm2=new_pm2,
              new_place=new_place,
              new_price=new_price,
              new_st=new_st,
              is_delivered_tab=False,
          )

          st.session_state["df_tr_xalia"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          _invalidate_headers_cache("TrXalia")
          st.error(f"❌ Σφάλμα: {e}")


def render_delivered_xalia_tab(
    df_xalia, df_customers, get_worksheet_fn, df_items=None
):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button(
        "🏠 ΑΡΧΙΚΗ", key="back_home_del_xalia", use_container_width=True
    ):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_xalia.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Χαλιά.")
    return

  price_m2_map = _build_price_m2_map(df_items)

  df_delivered = df_xalia[
      df_xalia["Status"].astype(str).str.strip().str.lower() == "παραδόθηκε"
  ].copy()

  if df_delivered.empty:
    st.info("Δεν υπάρχουν παραδομένα χαλιά.")
    return

  cust_phone_map = _build_cust_phone_map(df_customers)

  search_options = ["-- Όλοι οι Πελάτες --"]
  unique_customers = set()
  for _, row in df_delivered.iterrows():
    c_name = str(row.get("CustomerName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "").strip()
    if c_name:
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      unique_customers.add(display_str)
  search_options.extend(sorted(list(unique_customers)))

  search_selection = st.selectbox(
      "🔎 Αναζήτηση Πελάτη (Πληκτρολογήστε όνομα ή τηλέφωνο):",
      options=search_options,
      index=0,
      key="search_del_xalia_selectbox",
  )

  if search_selection != "-- Όλοι οι Πελάτες --":
    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection
    df_filtered = df_delivered[df_delivered.apply(match_selected, axis=1)]
  else:
    df_filtered = df_delivered

  if df_filtered.empty:
    st.warning("⚠️ Δεν βρέθηκαν παραδομένες εγγραφές.")
    return

  total_pages = max(1, math.ceil(len(df_filtered) / PAGE_SIZE))
  c_p1, c_p2 = st.columns([1.0, 4.0])
  with c_p1:
    selected_page = _render_page_select(total_pages, key_prefix="del_xalia")
  df_page, total, _, start_idx, end_idx = _get_page_slice(
      df_filtered,
      page_size=PAGE_SIZE,
      key_prefix="del_xalia",
      page_override=selected_page,
  )
  with c_p2:
    _render_page_counter(total, start_idx, end_idx)

  ws = get_worksheet_fn("TrXalia")

  for idx, row in df_page.iterrows():
    tr_id = str(row["TransactionID"])
    c_name = row.get("CustomerName", "Άγνωστος")
    code_val = str(row.get("Code", "-"))
    place_val = row.get("Place", row.get("Shelf", "-"))
    item_name = str(row.get("ItName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "-")
    date_out = row.get("DateOut", "-")

    price_val = parse_price_safe(row.get("TotalPrice", 0.0))
    default_pm2 = price_m2_map.get(item_name.lower(), 0.0)
    init_pm2 = _get_row_price_m2(row, default_pm2)

    expander_label = _build_xalia_delivered_label(
        tr_id, c_name, phone_show, code_val, price_val, date_out, item_name
    )

    with st.expander(expander_label):
      new_len, new_hei, m2_val, new_pm2, new_place, new_price, new_st = (
          _render_xalia_dims_and_price_inputs(
              row=row,
              place_val=place_val,
              price_val=price_val,
              init_price_m2=init_pm2,
              key_prefix="d_",
              tr_id=tr_id,
          )
      )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_dx_{tr_id}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2

          _save_xalia_row(
              ws=ws,
              sheet_row=sheet_row,
              new_len=new_len,
              new_hei=new_hei,
              m2_val=m2_val,
              new_pm2=new_pm2,
              new_place=new_place,
              new_price=new_price,
              new_st=new_st,
              is_delivered_tab=True,
          )

          st.session_state["df_tr_xalia"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          _invalidate_headers_cache("TrXalia")
          st.error(f"❌ Σφάλμα: {e}")


def render_edit_items_tab(df_items_trans, df_customers, get_worksheet_fn):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button("🏠 ΑΡΧΙΚΗ", key="back_home_items", use_container_width=True):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_items_trans is None or df_items_trans.empty:
    try:
      ws_ti = get_worksheet_fn("TrItems")
      data_ti = ws_ti.get_all_records()
      df_items_trans = pd.DataFrame(data_ti) if data_ti else pd.DataFrame()
      st.session_state["df_tr_items"] = df_items_trans
    except Exception as e:
      st.error(f"Σφάλμα φόρτωσης TrItems: {e}")
      return

  if df_items_trans.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Ρούχα.")
    return

  df_items_trans.columns = [str(c).strip() for c in df_items_trans.columns]

  if "Status" in df_items_trans.columns:
    df_active = df_items_trans[
        df_items_trans["Status"].astype(str).str.strip().str.lower()
        != "παραδόθηκε"
    ].copy()
  else:
    df_active = df_items_trans.copy()

  if df_active.empty:
    st.success("🎉 Δεν υπάρχουν εκκρεμότητες στα ρούχα!")
    return

  cust_phone_map = _build_cust_phone_map(df_customers)

  search_options = ["-- Όλοι οι Πελάτες --"]
  unique_customers = set()
  for _, row in df_active.iterrows():
    c_name = str(row.get("CustomerName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "").strip()
    if c_name:
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      unique_customers.add(display_str)
  search_options.extend(sorted(list(unique_customers)))

  search_selection = st.selectbox(
      "🔎 Αναζήτηση Πελάτη (Πληκτρολογήστε όνομα ή τηλέφωνο):",
      options=search_options,
      index=0,
      key="search_items_selectbox",
  )

  date_col_candidates = [
      "DateIn",
      "Date",
      "CreatedAt",
      "DateCreated",
      "Imerominia",
      "Ημερομηνία Παραλαβής",
      "Ημερομηνία",
  ]
  date_col = next(
      (c for c in date_col_candidates if c in df_active.columns), None
  )

  available_statuses = (
      sorted(
          df_active["Status"]
          .dropna()
          .astype(str)
          .str.strip()
          .replace("", pd.NA)
          .dropna()
          .unique()
          .tolist()
      )
      if "Status" in df_active.columns
      else []
  )

  col_f1, col_f2, col_f3, col_f4, col_f5 = st.columns(
      [1.05, 1.15, 1.15, 0.85, 1.55]
  )
  with col_f1:
    price_filter = st.selectbox(
        "💶 Τιμή", ["Όλες", "Τιμή 0€", "Τιμή > 0€"], index=0, key="flt_price_items"
    )
  with col_f2:
    date_filter = st.selectbox(
        "📅 Ημερομηνία Παραλαβής",
        ["Όλες", "Σημερινή"],
        index=0,
        key="flt_date_items",
    )
  with col_f3:
    status_filter = st.selectbox(
        "📌 Κατάσταση",
        ["Όλες"] + available_statuses,
        index=0,
        key="flt_status_items",
    )

  df_filtered = df_active.copy()

  if search_selection != "-- Όλοι οι Πελάτες --":
    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection
    df_filtered = df_filtered[df_filtered.apply(match_selected, axis=1)]

  if price_filter != "Όλες" and not df_filtered.empty:
    prices_series = df_filtered.get(
        "TotalPrice", pd.Series(0.0, index=df_filtered.index)
    ).apply(parse_price_safe)
    if price_filter == "Τιμή 0€":
      df_filtered = df_filtered[prices_series == 0.0]
    elif price_filter == "Τιμή > 0€":
      df_filtered = df_filtered[prices_series > 0.0]

  if date_filter == "Σημερινή" and not df_filtered.empty:
    if date_col:
      today_iso = datetime.now().strftime("%Y-%m-%d")
      today_gr = datetime.now().strftime("%d/%m/%Y")
      today_gr_short = today_gr
      try:
        today_gr_short = datetime.now().strftime("%#d/%#m/%Y")
      except Exception:
        pass
      col_as_str = df_filtered[date_col].astype(str)
      mask_today = (
          col_as_str.str.contains(today_iso, case=False, na=False)
          | col_as_str.str.contains(today_gr, case=False, na=False)
          | col_as_str.str.contains(today_gr_short, case=False, na=False)
      )
      df_filtered = df_filtered[mask_today]
    else:
      st.warning("⚠️ Δεν βρέθηκε στήλη ημερομηνίας παραλαβής στον πίνακα `TrItems`.")

  if (
      status_filter != "Όλες"
      and not df_filtered.empty
      and "Status" in df_filtered.columns
  ):
    df_filtered = df_filtered[
        df_filtered["Status"].astype(str).str.strip() == status_filter
    ]

  if df_filtered.empty:
    st.warning("⚠️ Δεν βρέθηκαν εγγραφές με τα επιλεγμένα φίλτρα.")
    return

  total_pages = max(1, math.ceil(len(df_filtered) / PAGE_SIZE))
  with col_f4:
    selected_page = _render_page_select(total_pages, key_prefix="edit_items")

  df_page, total, _, start_idx, end_idx = _get_page_slice(
      df_filtered,
      page_size=PAGE_SIZE,
      key_prefix="edit_items",
      page_override=selected_page,
  )
  with col_f5:
    _render_page_counter(total, start_idx, end_idx)

  ws = get_worksheet_fn("TrItems")

  for idx, row in df_page.iterrows():
    tr_id = str(row.get("TransactionID", ""))
    c_name = row.get("CustomerName", "Άγνωστος")
    phone_show = cust_phone_map.get(c_name, "-")
    place_val = row.get("Place", row.get("Shelf", "-"))
    status_val = row.get("Status", "-")
    item_name = row.get("ItName", "")
    curr_pr = parse_price_safe(row.get("TotalPrice", 0.0))

    expander_label = _build_items_active_label(
        tr_id, c_name, phone_show, place_val, curr_pr, status_val, item_name
    )

    with st.expander(expander_label):
      col1, col2, col3 = st.columns(3)
      with col1:
        new_place = st.text_input(
            "Ράφι / Θέση", value=str(place_val), key=f"plc_it_{tr_id}"
        )
      with col2:
        new_price = st.number_input(
            "Τιμή (€)", value=curr_pr, step=0.5, key=f"prc_it_{tr_id}"
        )
      with col3:
        curr_st = str(status_val).strip()
        new_st = st.selectbox(
            "Κατάσταση",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(curr_st)
            if curr_st in STATUS_OPTIONS
            else 0,
            key=f"st_it_{tr_id}",
        )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_it_{tr_id}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2
          cols = _get_cached_headers(ws, "TrItems")

          place_col_name = (
              "Place" if "Place" in cols else ("Shelf" if "Shelf" in cols else None)
          )
          if place_col_name:
            ws.update_cell(
                sheet_row, cols.index(place_col_name) + 1, new_place
            )
          if "TotalPrice" in cols:
            ws.update_cell(sheet_row, cols.index("TotalPrice") + 1, new_price)
          if "Status" in cols:
            ws.update_cell(sheet_row, cols.index("Status") + 1, new_st)
            if new_st == "Παραδόθηκε" and "DateOut" in cols:
              ws.update_cell(
                  sheet_row,
                  cols.index("DateOut") + 1,
                  datetime.now().strftime("%Y-%m-%d %H:%M"),
              )

          st.session_state["df_tr_items"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          _invalidate_headers_cache("TrItems")
          st.error(f"❌ Σφάλμα: {e}")


def render_delivered_items_tab(df_items_trans, df_customers, get_worksheet_fn):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button(
        "🏠 ΑΡΧΙΚΗ", key="back_home_del_items", use_container_width=True
    ):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_items_trans is None or df_items_trans.empty:
    try:
      ws_ti = get_worksheet_fn("TrItems")
      data_ti = ws_ti.get_all_records()
      df_items_trans = pd.DataFrame(data_ti) if data_ti else pd.DataFrame()
      st.session_state["df_tr_items"] = df_items_trans
    except Exception as e:
      st.error(f"Σφάλμα φόρτωσης TrItems: {e}")
      return

  if df_items_trans.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Ρούχα.")
    return

  df_items_trans.columns = [str(c).strip() for c in df_items_trans.columns]

  if "Status" in df_items_trans.columns:
    df_delivered = df_items_trans[
        df_items_trans["Status"].astype(str).str.strip().str.lower()
        == "παραδόθηκε"
    ].copy()
  else:
    df_delivered = pd.DataFrame()

  if df_delivered.empty:
    st.info("Δεν υπάρχουν παραδομένα ρούχα.")
    return

  cust_phone_map = _build_cust_phone_map(df_customers)

  search_options = ["-- Όλοι οι Πελάτες --"]
  unique_customers = set()
  for _, row in df_delivered.iterrows():
    c_name = str(row.get("CustomerName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "").strip()
    if c_name:
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      unique_customers.add(display_str)
  search_options.extend(sorted(list(unique_customers)))

  search_selection = st.selectbox(
      "🔎 Αναζήτηση Πελάτη (Πληκτρολογήστε όνομα ή τηλέφωνο):",
      options=search_options,
      index=0,
      key="search_del_items_selectbox",
  )

  if search_selection != "-- Όλοι οι Πελάτες --":
    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection
    df_filtered = df_delivered[df_delivered.apply(match_selected, axis=1)]
  else:
    df_filtered = df_delivered

  if df_filtered.empty:
    st.warning("⚠️ Δεν βρέθηκαν παραδομένες εγγραφές.")
    return

  total_pages = max(1, math.ceil(len(df_filtered) / PAGE_SIZE))
  c_p1, c_p2 = st.columns([1.0, 4.0])
  with c_p1:
    selected_page = _render_page_select(total_pages, key_prefix="del_items")
  df_page, total, _, start_idx, end_idx = _get_page_slice(
      df_filtered,
      page_size=PAGE_SIZE,
      key_prefix="del_items",
      page_override=selected_page,
  )
  with c_p2:
    _render_page_counter(total, start_idx, end_idx)

  ws = get_worksheet_fn("TrItems")

  for idx, row in df_page.iterrows():
    tr_id = str(row.get("TransactionID", ""))
    c_name = row.get("CustomerName", "Άγνωστος")
    phone_show = cust_phone_map.get(c_name, "-")
    place_val = row.get("Place", row.get("Shelf", "-"))
    status_val = row.get("Status", "-")
    item_name = row.get("ItName", "")
    date_out = row.get("DateOut", "-")
    curr_pr = parse_price_safe(row.get("TotalPrice", 0.0))

    expander_label = _build_items_delivered_label(
        tr_id, c_name, phone_show, place_val, curr_pr, date_out, item_name
    )

    with st.expander(expander_label):
      col1, col2, col3 = st.columns(3)
      with col1:
        new_place = st.text_input(
            "Ράφι / Θέση", value=str(place_val), key=f"d_plc_it_{tr_id}"
        )
      with col2:
        new_price = st.number_input(
            "Τιμή (€)", value=curr_pr, step=0.5, key=f"d_prc_it_{tr_id}"
        )
      with col3:
        curr_st = str(status_val).strip()
        new_st = st.selectbox(
            "Κατάσταση",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(curr_st)
            if curr_st in STATUS_OPTIONS
            else 0,
            key=f"d_st_it_{tr_id}",
        )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_di_{tr_id}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2
          cols = _get_cached_headers(ws, "TrItems")

          place_col_name = (
              "Place" if "Place" in cols else ("Shelf" if "Shelf" in cols else None)
          )
          if place_col_name:
            ws.update_cell(
                sheet_row, cols.index(place_col_name) + 1, new_place
            )
          if "TotalPrice" in cols:
            ws.update_cell(sheet_row, cols.index("TotalPrice") + 1, new_price)
          if "Status" in cols:
            ws.update_cell(sheet_row, cols.index("Status") + 1, new_st)
            if new_st != "Παραδόθηκε" and "DateOut" in cols:
              ws.update_cell(sheet_row, cols.index("DateOut") + 1, "")

          st.session_state["df_tr_items"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          _invalidate_headers_cache("TrItems")
          st.error(f"❌ Σφάλμα: {e}")


def render_item_loading_tab(df_customers, df_items, get_worksheet_fn):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button(
        "🏠 ΑΡΧΙΚΗ", key="back_home_load_items", use_container_width=True
    ):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  st.subheader("📥 Παραλαβή / Καταχώρηση Ρούχων")

  if df_customers is None or df_customers.empty:
    st.warning("⚠️ Δεν βρέθηκαν πελάτες.")
    return

  df_cust = df_customers.copy()
  df_cust.columns = [str(c).strip() for c in df_cust.columns]
  name_col = next(
      (c for c in ["CuName", "Name", "CustomerName"] if c in df_cust.columns),
      None,
  )
  if not name_col:
    st.error("❌ Δεν βρέθηκε στήλη ονόματος πελάτη.")
    return

  cust_choices = ["-- Επιλέξτε Πελάτη --"] + sorted(
      df_cust[name_col].dropna().astype(str).str.strip().unique().tolist()
  )

  item_choices = ["-- Επιλέξτε Είδος --"]
  price_map = {}
  if df_items is not None and not df_items.empty:
    df_it = df_items.copy()
    df_it.columns = [str(c).strip() for c in df_it.columns]
    col_name_key = next(
        (ik for ik in ["ItName", "Name", "ItemName"] if ik in df_it.columns),
        None,
    )
    col_cat_key = next(
        (
            ck
            for ck in ["Category", "CAT", "CategoryName"]
            if ck in df_it.columns
        ),
        None,
    )
    if col_name_key:
      sub_it = df_it
      if col_cat_key:
        only_clothes = df_it[
            df_it[col_cat_key].astype(str).str.strip().str.lower() != "χαλιά"
        ]
        if not only_clothes.empty:
          sub_it = only_clothes
      names = sorted(
          sub_it[col_name_key].dropna().astype(str).str.strip().unique().tolist()
      )
      item_choices.extend(names)

      price_col = next(
          (
              c
              for c in ["Price", "UnitPrice", "TotalPrice", "Τιμή"]
              if c in df_it.columns
          ),
          None,
      )
      if price_col:
        for _, r in sub_it.iterrows():
          n = str(r.get(col_name_key, "")).strip()
          if n:
            price_map[n] = parse_price_safe(r.get(price_col, 0.0))

  with st.form("form_load_items", clear_on_submit=True):
    customer_name = st.selectbox("Πελάτης", cust_choices, index=0)
    c1, c2, c3 = st.columns(3)
    with c1:
      item_name = st.selectbox("Είδος", item_choices, index=0)
    with c2:
      qty = st.number_input("Τεμάχια", min_value=1, step=1, value=1)
    with c3:
      place = st.text_input("Ράφι / Θέση", value="")

    c4, c5 = st.columns(2)
    with c4:
      unit_price = st.number_input(
          "Τιμή (€)", min_value=0.0, step=0.5, format="%.2f", value=0.0
      )
    with c5:
      status = st.selectbox("Κατάσταση", STATUS_OPTIONS[:-1], index=0)

    notes = st.text_input("Σημειώσεις", value="")
    submitted = st.form_submit_button(
        "💾 Καταχώρηση Παραλαβής", type="primary", use_container_width=True
    )

  if submitted:
    if (
        customer_name == "-- Επιλέξτε Πελάτη --"
        or item_name == "-- Επιλέξτε Είδος --"
    ):
      st.error("❌ Επιλέξτε πελάτη και είδος.")
      return

    try:
      ws = get_worksheet_fn("TrItems")
      cols = _get_cached_headers(ws, "TrItems")
      existing_ids = ws.col_values(1)[1:]
      numeric_ids = []
      for x in existing_ids:
        try:
          numeric_ids.append(int(str(x).strip()))
        except Exception:
          pass
      next_id = (max(numeric_ids) + 1) if numeric_ids else 1

      final_price = (
          float(unit_price) * int(qty)
          if unit_price > 0
          else float(price_map.get(item_name, 0.0)) * int(qty)
      )
      now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

      row_dict = {
          "TransactionID": next_id,
          "CustomerName": customer_name,
          "ItName": item_name,
          "Qty": int(qty),
          "Place": place.strip(),
          "Shelf": place.strip(),
          "TotalPrice": round(final_price, 2),
          "Status": status,
          "DateIn": now_str,
          "DateOut": "",
          "Notes": notes.strip(),
      }

      if cols:
        new_row = [row_dict.get(c, "") for c in cols]
      else:
        new_row = [
            next_id,
            customer_name,
            item_name,
            int(qty),
            place.strip(),
            round(final_price, 2),
            status,
            now_str,
            "",
            notes.strip(),
        ]

      ws.append_row(new_row, value_input_option="USER_ENTERED")
      st.session_state["df_tr_items"] = pd.DataFrame(ws.get_all_records())
      st.success(f"✅ Καταχωρήθηκε #{next_id} ({customer_name} — {item_name}).")
      st.rerun()
    except Exception as e:
      _invalidate_headers_cache("TrItems")
      st.error(f"❌ Σφάλμα καταχώρησης: {e}")
from datetime import datetime
import math
import pandas as pd
import streamlit as st

STATUS_OPTIONS = [
    "Πλύσιμο",
    "Φύλαξη",
    "Πλύσιμο & Φύλαξη",
    "Έτοιμο",
    "Παραδόθηκε",
]

PAGE_SIZE = 30


def inject_imatio_styles():
  st.markdown(
      """
      <style id="imatio-pill-styles">
          .stButton > button {
              background-color: #36456b !important;
              color: #ffffff !important;
              border-radius: 7px !important;
              border: none !important;
              font-weight: 500 !important;
              height: 36px !important;
              min-height: 36px !important;
              padding: 0 12px !important;
              font-size: 12px !important;
          }
          .stButton > button:hover {
              background-color: #28334f !important;
          }
          div[data-testid="stExpander"] {
              margin-bottom: 5px !important;
          }
          div[data-testid="stExpander"] summary {
              display: flex !important;
              align-items: center !important;
              flex-wrap: wrap !important;
              gap: 5px !important;
              padding-top: 7px !important;
              padding-bottom: 7px !important;
          }
          div[data-testid="stExpander"] summary [data-testid="stMarkdownContainer"] p {
              display: flex !important;
              align-items: center !important;
              flex-wrap: wrap !important;
              gap: 5px !important;
              line-height: 1.4 !important;
              margin: 0 !important;
          }
          div[data-testid="stExpander"] summary code,
          div[data-testid="stExpander"] summary span code,
          div[data-testid="stExpander"] summary [data-testid="stMarkdownContainer"] code {
              background: #3b4663 !important;
              background-color: #3b4663 !important;
              color: #f8fafc !important;
              border: 1px solid #93c5fd !important;
              border-radius: 999px !important;
              padding: 2px 8px !important;
              margin: 0 !important;
              font-family: inherit !important;
              font-size: 12px !important;
              font-weight: 600 !important;
              white-space: nowrap !important;
          }
      </style>
      """,
      unsafe_allow_html=True,
  )


try:
  inject_imatio_styles()
except Exception:
  pass


def _clean_pill_text(val):
  return str(val).replace("`", "").strip()


def _price_pill(price_val):
  clean_p = _clean_pill_text(price_val)
  try:
    is_zero = float(price_val) == 0.0
  except Exception:
    is_zero = clean_p in ("0", "0.0", "0.00")
  if is_zero:
    return f"`🔴 Τιμή: {clean_p}€`"
  return f"`Τιμή: {clean_p}€`"


def _parse_dim_safe(val):
  if val is None or (isinstance(val, float) and pd.isna(val)):
    return 0.0
  s = str(val).strip().replace(",", ".")
  if not s:
    return 0.0
  try:
    return float(s)
  except Exception:
    return 0.0


def _get_cached_headers(ws, sheet_key):
  cache = st.session_state.setdefault("ws_headers_cache", {})
  if sheet_key not in cache or not cache[sheet_key]:
    cache[sheet_key] = [str(c).strip() for c in ws.row_values(1)]
  return cache[sheet_key]


def _invalidate_headers_cache(sheet_key):
  cache = st.session_state.get("ws_headers_cache", {})
  cache.pop(sheet_key, None)


def _get_page_slice(df, page_size=PAGE_SIZE, key_prefix="", page_override=None):
  total = len(df)
  total_pages = max(1, math.ceil(total / page_size))
  page_key = f"{key_prefix}_page"

  current_page = int(
      page_override if page_override is not None else st.session_state.get(page_key, 1)
  )
  current_page = max(1, min(current_page, total_pages))
  st.session_state[page_key] = current_page

  start_idx = (current_page - 1) * page_size
  end_idx = min(start_idx + page_size, total)
  return df.iloc[start_idx:end_idx], total, total_pages, start_idx, end_idx


def _render_page_select(total_pages, key_prefix=""):
  page_key = f"{key_prefix}_page"
  sel_key = f"{key_prefix}_sel"
  current_page = int(st.session_state.get(page_key, 1))
  current_page = max(1, min(current_page, total_pages))
  pages = list(range(1, total_pages + 1))
  selected_page = st.selectbox(
      "Σελίδα",
      options=pages,
      index=current_page - 1,
      key=sel_key,
  )
  st.session_state[page_key] = int(selected_page)
  return int(selected_page)


def _build_price_m2_map(df_items):
  price_map = {}
  if df_items is None or df_items.empty:
    return price_map

  df_it = df_items.copy()
  df_it.columns = [str(c).strip() for c in df_it.columns]

  name_col = next(
      (c for c in ["ItName", "Name", "ItemName"] if c in df_it.columns),
      None,
  )
  if not name_col:
    return price_map

  price_col = next(
      (
          c
          for c in [
              "Price m2",
              "PriceM2",
              "Price_m2",
              "Price per m2",
              "Τιμή m2",
              "Τιμή/τ.μ.",
          ]
          if c in df_it.columns
      ),
      None,
  )
  if not price_col and len(df_it.columns) >= 4:
    price_col = df_it.columns[3]

  if not price_col:
    return price_map

  for _, r in df_it.iterrows():
    it_name = str(r.get(name_col, "")).strip()
    if it_name:
      price_map[it_name.lower()] = parse_price_safe(r.get(price_col, 0.0))
  return price_map


def _get_row_price_m2(row, default_pm2):
  for col in ("Price m2", "Price_m2", "PriceM2", "UnitPrice", "PricePerSqm"):
    if col in row and pd.notnull(row[col]) and str(row[col]).strip() != "":
      val = parse_price_safe(row[col])
      if val > 0:
        return val
  return float(default_pm2)


def _save_xalia_row(
    ws,
    sheet_row,
    new_len,
    new_hei,
    m2_val,
    new_pm2,
    new_place,
    new_price,
    new_st,
    is_delivered_tab=False,
):
  cols = _get_cached_headers(ws, "TrXalia")
  col_map = {c.lower(): i + 1 for i, c in enumerate(cols)}

  if "length" in col_map:
    ws.update_cell(sheet_row, col_map["length"], new_len)
  if "height" in col_map:
    ws.update_cell(sheet_row, col_map["height"], new_hei)
  if "m2" in col_map:
    ws.update_cell(sheet_row, col_map["m2"], m2_val)

  pm2_col_idx = (
      col_map.get("price m2")
      or col_map.get("price_m2")
      or col_map.get("pricem2")
      or col_map.get("unitprice")
  )
  if pm2_col_idx:
    ws.update_cell(sheet_row, pm2_col_idx, float(new_pm2))

  place_col_idx = col_map.get("place") or col_map.get("shelf")
  if place_col_idx:
    ws.update_cell(sheet_row, place_col_idx, new_place)

  if "totalprice" in col_map:
    ws.update_cell(sheet_row, col_map["totalprice"], float(new_price))

  if "status" in col_map:
    ws.update_cell(sheet_row, col_map["status"], new_st)
    if "dateout" in col_map:
      if not is_delivered_tab and new_st == "Παραδόθηκε":
        ws.update_cell(
            sheet_row,
            col_map["dateout"],
            datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
      elif is_delivered_tab and new_st != "Παραδόθηκε":
        ws.update_cell(sheet_row, col_map["dateout"], "")


def _build_xalia_active_label(
    tr_id,
    c_name,
    phone_show,
    code_val,
    place_val,
    price_val,
    status_val,
    item_name,
):
  is_etoimo = str(status_val).strip().lower() == "έτοιμο"
  prefix = "🔵" if is_etoimo else "📌"
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Barcode: {_clean_pill_text(code_val)}`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  pills.append(_price_pill(price_val))
  pills.append(f"`Κατάσταση: {_clean_pill_text(status_val)}`")
  return f"{prefix} " + " ".join(pills)


def _build_xalia_delivered_label(
    tr_id, c_name, phone_show, code_val, price_val, date_out, item_name
):
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Barcode: {_clean_pill_text(code_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  pills.append(_price_pill(price_val))
  pills.append("`Κατάσταση: Παραδόθηκε`")
  pills.append(f"`Παράδοση: {_clean_pill_text(date_out)}`")
  return "✅ " + " ".join(pills)


def _build_items_active_label(
    tr_id, c_name, phone_show, place_val, price_val, status_val, item_name
):
  is_etoimo = str(status_val).strip().lower() == "έτοιμο"
  prefix = "🔵" if is_etoimo else "📌"
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  pills.append(_price_pill(price_val))
  pills.append(f"`Κατάσταση: {_clean_pill_text(status_val)}`")
  return f"{prefix} " + " ".join(pills)


def _build_items_delivered_label(
    tr_id, c_name, phone_show, place_val, price_val, date_out, item_name
):
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  pills.append(_price_pill(price_val))
  pills.append("`Κατάσταση: Παραδόθηκε`")
  pills.append(f"`Παράδοση: {_clean_pill_text(date_out)}`")
  return "✅ " + " ".join(pills)


def parse_price_safe(val):
  if pd.isna(val) or val == "" or val is None:
    return 0.0
  if isinstance(val, (int, float)):
    return float(val)
  s_val = str(val).strip().replace("€", "").replace(" ", "")
  if not s_val:
    return 0.0
  s_val = (
      s_val.replace(".", "").replace(",", ".")
      if "," in s_val and "." in s_val
      else s_val.replace(",", ".")
  )
  try:
    return float(s_val)
  except Exception:
    return 0.0


def _sync_xalia_calc(len_key, hei_key, pm2_key, prc_key, m2_view_key):
  l_val = _parse_dim_safe(st.session_state.get(len_key, 0.0))
  h_val = _parse_dim_safe(st.session_state.get(hei_key, 0.0))
  pm2_val = parse_price_safe(st.session_state.get(pm2_key, 0.0))

  m2_val = round(l_val * h_val, 2)
  st.session_state[m2_view_key] = f"{m2_val:.2f}"

  if l_val > 0 and h_val > 0 and pm2_val > 0:
    st.session_state[prc_key] = round(m2_val * pm2_val, 2)


def _render_xalia_dims_and_price_inputs(
    row,
    place_val,
    price_val,
    init_price_m2,
    key_prefix,
    tr_id,
):
  len_key = f"{key_prefix}len_{tr_id}"
  hei_key = f"{key_prefix}hei_{tr_id}"
  pm2_key = f"{key_prefix}pm2_{tr_id}"
  prc_key = f"{key_prefix}prc_{tr_id}"
  m2_view_key = f"{key_prefix}m2_view_{tr_id}"

  init_len = _parse_dim_safe(row.get("Length", ""))
  init_hei = _parse_dim_safe(row.get("Height", ""))
  init_m2 = round(init_len * init_hei, 2)

  if len_key not in st.session_state:
    st.session_state[len_key] = init_len
  if hei_key not in st.session_state:
    st.session_state[hei_key] = init_hei
  if pm2_key not in st.session_state:
    st.session_state[pm2_key] = float(init_price_m2)
  if prc_key not in st.session_state:
    st.session_state[prc_key] = float(price_val)
  if m2_view_key not in st.session_state:
    st.session_state[m2_view_key] = f"{init_m2:.2f}"

  cb_kwargs = dict(
      on_change=_sync_xalia_calc,
      args=(len_key, hei_key, pm2_key, prc_key, m2_view_key),
  )

  c_len, c_hei, c_m2, c_pm2, c_prc = st.columns([1, 1, 0.9, 1, 1.1])
  with c_len:
    new_len = st.number_input(
        "Μήκος (m)",
        min_value=0.0,
        step=0.05,
        format="%.2f",
        key=len_key,
        **cb_kwargs,
    )
  with c_hei:
    new_hei = st.number_input(
        "Ύψος (m)",
        min_value=0.0,
        step=0.05,
        format="%.2f",
        key=hei_key,
        **cb_kwargs,
    )
  with c_m2:
    st.text_input("Σύνολο m²", disabled=True, key=m2_view_key)
  with c_pm2:
    new_pm2 = st.number_input(
        "Τιμή / m² (€)",
        min_value=0.0,
        step=0.5,
        format="%.2f",
        key=pm2_key,
        **cb_kwargs,
    )
  with c_prc:
    new_price = st.number_input(
        "Τιμή (€)", min_value=0.0, step=0.5, format="%.2f", key=prc_key
    )

  m2_after = round(float(new_len) * float(new_hei), 2)
  expected_view = f"{m2_after:.2f}"
  if st.session_state.get(m2_view_key) != expected_view:
    st.session_state[m2_view_key] = expected_view

  col_plc, col_st = st.columns([1.3, 1])
  with col_plc:
    new_place = st.text_input(
        "Θέση", value=str(place_val), key=f"{key_prefix}plc_{tr_id}"
    )
  with col_st:
    curr_st = row.get("Status", STATUS_OPTIONS[0])
    new_st = st.selectbox(
        "Κατάσταση",
        STATUS_OPTIONS,
        index=STATUS_OPTIONS.index(curr_st)
        if curr_st in STATUS_OPTIONS
        else 0,
        key=f"{key_prefix}st_x_{tr_id}",
    )

  return str(new_len), str(new_hei), m2_after, new_pm2, new_place, new_price, new_st


def _build_cust_phone_map(df_customers):
  cust_phone_map = {}
  if df_customers is None or df_customers.empty:
    return cust_phone_map
  df_cust_copy = df_customers.copy()
  df_cust_copy.columns = [str(c).strip() for c in df_cust_copy.columns]
  c_name_col = next(
      (c for c in ["CuName", "Name", "CustomerName"] if c in df_cust_copy.columns),
      None,
  )
  if not c_name_col:
    return cust_phone_map

  for _, c_row in df_cust_copy.iterrows():
    cust_name = str(c_row[c_name_col]).strip()
    phones = []
    for p_col in ["CuMobile", "CuPhone", "Mobile", "Phone", "TEL", "Τηλέφωνο"]:
      if p_col in df_cust_copy.columns and pd.notnull(c_row[p_col]):
        clean_p = (
            str(c_row[p_col])
            .replace(" ", "")
            .replace("-", "")
            .replace("+", "")
            .replace("(", "")
            .replace(")", "")
            .strip()
        )
        if clean_p:
          phones.append(clean_p)
    cust_phone_map[cust_name] = " ".join(phones)
  return cust_phone_map


def render_edit_xalia_tab(df_xalia, df_customers, df_items, get_worksheet_fn):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button("🏠 ΑΡΧΙΚΗ", key="back_home_xalia", use_container_width=True):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_xalia.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Χαλιά.")
    return

  price_m2_map = _build_price_m2_map(df_items)

  df_active = df_xalia[
      df_xalia["Status"].astype(str).str.strip().str.lower() != "παραδόθηκε"
  ].copy()

  if df_items is not None and not df_items.empty:
    df_items_copy = df_items.copy()
    df_items_copy.columns = [str(c).strip() for c in df_items_copy.columns]
    col_name_key = next(
        (ik for ik in ["ItName", "Name", "ItemName"] if ik in df_items_copy.columns),
        None,
    )
    col_cat_key = next(
        (
            ck
            for ck in ["Category", "CAT", "CategoryName"]
            if ck in df_items_copy.columns
        ),
        None,
    )

    if col_name_key and col_cat_key:
      xalia_items_list = (
          df_items_copy[
              df_items_copy[col_cat_key].astype(str).str.strip().str.lower()
              == "χαλιά"
          ][col_name_key]
          .dropna()
          .astype(str)
          .str.strip()
          .tolist()
      )
      if xalia_items_list:
        df_active = df_active[
            df_active["ItName"].astype(str).str.strip().isin(xalia_items_list)
        ]

  if df_active.empty:
    st.success("🎉 Δεν υπάρχουν εκκρεμότητες στα χαλιά!")
    return

  cust_phone_map = _build_cust_phone_map(df_customers)

  search_options = ["-- Όλοι οι Πελάτες --"]
  unique_customers = set()
  for _, row in df_active.iterrows():
    c_name = str(row.get("CustomerName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "").strip()
    if c_name:
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      unique_customers.add(display_str)
  search_options.extend(sorted(list(unique_customers)))

  search_selection = st.selectbox(
      "🔎 Αναζήτηση Πελάτη (Πληκτρολογήστε όνομα ή τηλέφωνο):",
      options=search_options,
      index=0,
      key="search_xalia_selectbox",
  )

  date_col_candidates = [
      "DateIn",
      "Date",
      "CreatedAt",
      "DateCreated",
      "Imerominia",
      "Ημερομηνία Παραλαβής",
      "Ημερομηνία",
  ]
  date_col = next(
      (c for c in date_col_candidates if c in df_active.columns), None
  )

  available_statuses = (
      sorted(
          df_active["Status"]
          .dropna()
          .astype(str)
          .str.strip()
          .replace("", pd.NA)
          .dropna()
          .unique()
          .tolist()
      )
      if "Status" in df_active.columns
      else []
  )


    
  col_f1, col_f2, col_f3, col_f4, col_f5 = st.columns(
      [1.15, 1.25, 1.25, 0.9, 1.15]
  )
  with col_f1:
    price_filter = st.selectbox(
        "💶 Τιμή", ["Όλες", "Τιμή 0€", "Τιμή > 0€"], index=0, key="flt_price_xalia"
    )
  with col_f2:
    date_filter = st.selectbox(
        "📅 Ημερομηνία Παραλαβής",
        ["Όλες", "Σημερινή"],
        index=0,
        key="flt_date_xalia",
    )
  with col_f3:
    status_filter = st.selectbox(
        "📌 Κατάσταση",
        ["Όλες"] + available_statuses,
        index=0,
        key="flt_status_xalia",
    )
  with col_f5:
    st.markdown(
        f"<div style='padding-top:30px;font-size:14px;font-weight:600;white-space:nowrap;'>"
        f"{total} εγγρ. · {start_idx + 1}–{end_idx}</div>",
        unsafe_allow_html=True,
    )

  df_filtered = df_active.copy()

  if search_selection != "-- Όλοι οι Πελάτες --":
    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection
    df_filtered = df_filtered[df_filtered.apply(match_selected, axis=1)]

  if price_filter != "Όλες" and not df_filtered.empty:
    prices_series = df_filtered.get(
        "TotalPrice", pd.Series(0.0, index=df_filtered.index)
    ).apply(parse_price_safe)
    if price_filter == "Τιμή 0€":
      df_filtered = df_filtered[prices_series == 0.0]
    elif price_filter == "Τιμή > 0€":
      df_filtered = df_filtered[prices_series > 0.0]

  if date_filter == "Σημερινή" and not df_filtered.empty:
    if date_col:
      today_iso = datetime.now().strftime("%Y-%m-%d")
      today_gr = datetime.now().strftime("%d/%m/%Y")
      today_gr_short = today_gr
      try:
        today_gr_short = datetime.now().strftime("%#d/%#m/%Y")
      except Exception:
        pass
      col_as_str = df_filtered[date_col].astype(str)
      mask_today = (
          col_as_str.str.contains(today_iso, case=False, na=False)
          | col_as_str.str.contains(today_gr, case=False, na=False)
          | col_as_str.str.contains(today_gr_short, case=False, na=False)
      )
      df_filtered = df_filtered[mask_today]
    else:
      st.warning("⚠️ Δεν βρέθηκε στήλη ημερομηνίας παραλαβής στον πίνακα `TrXalia`.")

  if (
      status_filter != "Όλες"
      and not df_filtered.empty
      and "Status" in df_filtered.columns
  ):
    df_filtered = df_filtered[
        df_filtered["Status"].astype(str).str.strip() == status_filter
    ]

  if df_filtered.empty:
    st.warning("⚠️ Δεν βρέθηκαν ενεργές εγγραφές με τα επιλεγμένα φίλτρα.")
    return

  total_pages = max(1, math.ceil(len(df_filtered) / PAGE_SIZE))
  with col_f4:
    selected_page = _render_page_select(total_pages, key_prefix="edit_xalia")

  df_page, total, _, start_idx, end_idx = _get_page_slice(
      df_filtered,
      page_size=PAGE_SIZE,
      key_prefix="edit_xalia",
      page_override=selected_page,
  )
  with col_f5:
    st.markdown(
        f"<div style='padding-top:32px;font-size:12px;white-space:nowrap;'>"
        f"<b>{total}</b> εγγρ. · <b>{start_idx + 1}–{end_idx}</b></div>",
        unsafe_allow_html=True,
    )

  ws = get_worksheet_fn("TrXalia")

  for idx, row in df_page.iterrows():
    tr_id = str(row["TransactionID"])
    c_name = row.get("CustomerName", "Άγνωστος")
    code_val = str(row.get("Code", "-"))
    place_val = row.get("Place", row.get("Shelf", "-"))
    status_val = row.get("Status", "-")
    item_name = str(row.get("ItName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "-")

    price_val = parse_price_safe(row.get("TotalPrice", 0.0))
    default_pm2 = price_m2_map.get(item_name.lower(), 0.0)
    init_pm2 = _get_row_price_m2(row, default_pm2)

    expander_label = _build_xalia_active_label(
        tr_id,
        c_name,
        phone_show,
        code_val,
        place_val,
        price_val,
        status_val,
        item_name,
    )

    with st.expander(expander_label):
      new_len, new_hei, m2_val, new_pm2, new_place, new_price, new_st = (
          _render_xalia_dims_and_price_inputs(
              row=row,
              place_val=place_val,
              price_val=price_val,
              init_price_m2=init_pm2,
              key_prefix="",
              tr_id=tr_id,
          )
      )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_x_{tr_id}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2

          _save_xalia_row(
              ws=ws,
              sheet_row=sheet_row,
              new_len=new_len,
              new_hei=new_hei,
              m2_val=m2_val,
              new_pm2=new_pm2,
              new_place=new_place,
              new_price=new_price,
              new_st=new_st,
              is_delivered_tab=False,
          )

          st.session_state["df_tr_xalia"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          _invalidate_headers_cache("TrXalia")
          st.error(f"❌ Σφάλμα: {e}")


def render_delivered_xalia_tab(
    df_xalia, df_customers, get_worksheet_fn, df_items=None
):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button(
        "🏠 ΑΡΧΙΚΗ", key="back_home_del_xalia", use_container_width=True
    ):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_xalia.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Χαλιά.")
    return

  price_m2_map = _build_price_m2_map(df_items)

  df_delivered = df_xalia[
      df_xalia["Status"].astype(str).str.strip().str.lower() == "παραδόθηκε"
  ].copy()

  if df_delivered.empty:
    st.info("Δεν υπάρχουν παραδομένα χαλιά.")
    return

  cust_phone_map = _build_cust_phone_map(df_customers)

  search_options = ["-- Όλοι οι Πελάτες --"]
  unique_customers = set()
  for _, row in df_delivered.iterrows():
    c_name = str(row.get("CustomerName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "").strip()
    if c_name:
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      unique_customers.add(display_str)
  search_options.extend(sorted(list(unique_customers)))

  search_selection = st.selectbox(
      "🔎 Αναζήτηση Πελάτη (Πληκτρολογήστε όνομα ή τηλέφωνο):",
      options=search_options,
      index=0,
      key="search_del_xalia_selectbox",
  )

  if search_selection != "-- Όλοι οι Πελάτες --":
    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection
    df_filtered = df_delivered[df_delivered.apply(match_selected, axis=1)]
  else:
    df_filtered = df_delivered

  if df_filtered.empty:
    st.warning("⚠️ Δεν βρέθηκαν παραδομένες εγγραφές.")
    return

  total_pages = max(1, math.ceil(len(df_filtered) / PAGE_SIZE))
  c_p1, c_p2 = st.columns([1.2, 3.8])
  with c_p1:
    selected_page = _render_page_select(total_pages, key_prefix="del_xalia")
  df_page, total, _, start_idx, end_idx = _get_page_slice(
      df_filtered,
      page_size=PAGE_SIZE,
      key_prefix="del_xalia",
      page_override=selected_page,
  )
  with c_p2:
    st.markdown(
        f"<div style='padding-top:32px;font-size:12px;'>"
        f"<b>{total}</b> εγγραφές · <b>{start_idx + 1}–{end_idx}</b></div>",
        unsafe_allow_html=True,
    )

  ws = get_worksheet_fn("TrXalia")

  for idx, row in df_page.iterrows():
    tr_id = str(row["TransactionID"])
    c_name = row.get("CustomerName", "Άγνωστος")
    code_val = str(row.get("Code", "-"))
    place_val = row.get("Place", row.get("Shelf", "-"))
    item_name = str(row.get("ItName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "-")
    date_out = row.get("DateOut", "-")

    price_val = parse_price_safe(row.get("TotalPrice", 0.0))
    default_pm2 = price_m2_map.get(item_name.lower(), 0.0)
    init_pm2 = _get_row_price_m2(row, default_pm2)

    expander_label = _build_xalia_delivered_label(
        tr_id, c_name, phone_show, code_val, price_val, date_out, item_name
    )

    with st.expander(expander_label):
      new_len, new_hei, m2_val, new_pm2, new_place, new_price, new_st = (
          _render_xalia_dims_and_price_inputs(
              row=row,
              place_val=place_val,
              price_val=price_val,
              init_price_m2=init_pm2,
              key_prefix="d_",
              tr_id=tr_id,
          )
      )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_dx_{tr_id}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2

          _save_xalia_row(
              ws=ws,
              sheet_row=sheet_row,
              new_len=new_len,
              new_hei=new_hei,
              m2_val=m2_val,
              new_pm2=new_pm2,
              new_place=new_place,
              new_price=new_price,
              new_st=new_st,
              is_delivered_tab=True,
          )

          st.session_state["df_tr_xalia"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          _invalidate_headers_cache("TrXalia")
          st.error(f"❌ Σφάλμα: {e}")


def render_edit_items_tab(df_items_trans, df_customers, get_worksheet_fn):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button("🏠 ΑΡΧΙΚΗ", key="back_home_items", use_container_width=True):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_items_trans is None or df_items_trans.empty:
    try:
      ws_ti = get_worksheet_fn("TrItems")
      data_ti = ws_ti.get_all_records()
      df_items_trans = pd.DataFrame(data_ti) if data_ti else pd.DataFrame()
      st.session_state["df_tr_items"] = df_items_trans
    except Exception as e:
      st.error(f"Σφάλμα φόρτωσης TrItems: {e}")
      return

  if df_items_trans.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Ρούχα.")
    return

  df_items_trans.columns = [str(c).strip() for c in df_items_trans.columns]

  if "Status" in df_items_trans.columns:
    df_active = df_items_trans[
        df_items_trans["Status"].astype(str).str.strip().str.lower()
        != "παραδόθηκε"
    ].copy()
  else:
    df_active = df_items_trans.copy()

  if df_active.empty:
    st.success("🎉 Δεν υπάρχουν εκκρεμότητες στα ρούχα!")
    return

  cust_phone_map = _build_cust_phone_map(df_customers)

  search_options = ["-- Όλοι οι Πελάτες --"]
  unique_customers = set()
  for _, row in df_active.iterrows():
    c_name = str(row.get("CustomerName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "").strip()
    if c_name:
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      unique_customers.add(display_str)
  search_options.extend(sorted(list(unique_customers)))

  search_selection = st.selectbox(
      "🔎 Αναζήτηση Πελάτη (Πληκτρολογήστε όνομα ή τηλέφωνο):",
      options=search_options,
      index=0,
      key="search_items_selectbox",
  )

  date_col_candidates = [
      "DateIn",
      "Date",
      "CreatedAt",
      "DateCreated",
      "Imerominia",
      "Ημερομηνία Παραλαβής",
      "Ημερομηνία",
  ]
  date_col = next(
      (c for c in date_col_candidates if c in df_active.columns), None
  )

  available_statuses = (
      sorted(
          df_active["Status"]
          .dropna()
          .astype(str)
          .str.strip()
          .replace("", pd.NA)
          .dropna()
          .unique()
          .tolist()
      )
      if "Status" in df_active.columns
      else []
  )

  col_f1, col_f2, col_f3, col_f4, col_f5 = st.columns(
      [1.15, 1.25, 1.25, 0.9, 1.15]
  )
  with col_f1:
    price_filter = st.selectbox(
        "💶 Τιμή", ["Όλες", "Τιμή 0€", "Τιμή > 0€"], index=0, key="flt_price_items"
    )
  with col_f2:
    date_filter = st.selectbox(
        "📅 Ημερομηνία Παραλαβής",
        ["Όλες", "Σημερινή"],
        index=0,
        key="flt_date_items",
    )
  with col_f3:
    status_filter = st.selectbox(
        "📌 Κατάσταση",
        ["Όλες"] + available_statuses,
        index=0,
        key="flt_status_items",
    )

  df_filtered = df_active.copy()

  if search_selection != "-- Όλοι οι Πελάτες --":
    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection
    df_filtered = df_filtered[df_filtered.apply(match_selected, axis=1)]

  if price_filter != "Όλες" and not df_filtered.empty:
    prices_series = df_filtered.get(
        "TotalPrice", pd.Series(0.0, index=df_filtered.index)
    ).apply(parse_price_safe)
    if price_filter == "Τιμή 0€":
      df_filtered = df_filtered[prices_series == 0.0]
    elif price_filter == "Τιμή > 0€":
      df_filtered = df_filtered[prices_series > 0.0]

  if date_filter == "Σημερινή" and not df_filtered.empty:
    if date_col:
      today_iso = datetime.now().strftime("%Y-%m-%d")
      today_gr = datetime.now().strftime("%d/%m/%Y")
      today_gr_short = today_gr
      try:
        today_gr_short = datetime.now().strftime("%#d/%#m/%Y")
      except Exception:
        pass
      col_as_str = df_filtered[date_col].astype(str)
      mask_today = (
          col_as_str.str.contains(today_iso, case=False, na=False)
          | col_as_str.str.contains(today_gr, case=False, na=False)
          | col_as_str.str.contains(today_gr_short, case=False, na=False)
      )
      df_filtered = df_filtered[mask_today]
    else:
      st.warning("⚠️ Δεν βρέθηκε στήλη ημερομηνίας παραλαβής στον πίνακα `TrItems`.")

  if (
      status_filter != "Όλες"
      and not df_filtered.empty
      and "Status" in df_filtered.columns
  ):
    df_filtered = df_filtered[
        df_filtered["Status"].astype(str).str.strip() == status_filter
    ]

  if df_filtered.empty:
    st.warning("⚠️ Δεν βρέθηκαν εγγραφές με τα επιλεγμένα φίλτρα.")
    return

  total_pages = max(1, math.ceil(len(df_filtered) / PAGE_SIZE))
  with col_f4:
    selected_page = _render_page_select(total_pages, key_prefix="edit_items")

  df_page, total, _, start_idx, end_idx = _get_page_slice(
      df_filtered,
      page_size=PAGE_SIZE,
      key_prefix="edit_items",
      page_override=selected_page,
  )
  with col_f5:
    st.markdown(
        f"<div style='padding-top:32px;font-size:12px;white-space:nowrap;'>"
        f"<b>{total}</b> εγγρ. · <b>{start_idx + 1}–{end_idx}</b></div>",
        unsafe_allow_html=True,
    )

  ws = get_worksheet_fn("TrItems")

  for idx, row in df_page.iterrows():
    tr_id = str(row.get("TransactionID", ""))
    c_name = row.get("CustomerName", "Άγνωστος")
    phone_show = cust_phone_map.get(c_name, "-")
    place_val = row.get("Place", row.get("Shelf", "-"))
    status_val = row.get("Status", "-")
    item_name = row.get("ItName", "")
    curr_pr = parse_price_safe(row.get("TotalPrice", 0.0))

    expander_label = _build_items_active_label(
        tr_id, c_name, phone_show, place_val, curr_pr, status_val, item_name
    )

    with st.expander(expander_label):
      col1, col2, col3 = st.columns(3)
      with col1:
        new_place = st.text_input(
            "Ράφι / Θέση", value=str(place_val), key=f"plc_it_{tr_id}"
        )
      with col2:
        new_price = st.number_input(
            "Τιμή (€)", value=curr_pr, step=0.5, key=f"prc_it_{tr_id}"
        )
      with col3:
        curr_st = str(status_val).strip()
        new_st = st.selectbox(
            "Κατάσταση",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(curr_st)
            if curr_st in STATUS_OPTIONS
            else 0,
            key=f"st_it_{tr_id}",
        )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_it_{tr_id}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2
          cols = _get_cached_headers(ws, "TrItems")

          place_col_name = (
              "Place" if "Place" in cols else ("Shelf" if "Shelf" in cols else None)
          )
          if place_col_name:
            ws.update_cell(
                sheet_row, cols.index(place_col_name) + 1, new_place
            )
          if "TotalPrice" in cols:
            ws.update_cell(sheet_row, cols.index("TotalPrice") + 1, new_price)
          if "Status" in cols:
            ws.update_cell(sheet_row, cols.index("Status") + 1, new_st)
            if new_st == "Παραδόθηκε" and "DateOut" in cols:
              ws.update_cell(
                  sheet_row,
                  cols.index("DateOut") + 1,
                  datetime.now().strftime("%Y-%m-%d %H:%M"),
              )

          st.session_state["df_tr_items"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          _invalidate_headers_cache("TrItems")
          st.error(f"❌ Σφάλμα: {e}")


def render_delivered_items_tab(df_items_trans, df_customers, get_worksheet_fn):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button(
        "🏠 ΑΡΧΙΚΗ", key="back_home_del_items", use_container_width=True
    ):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_items_trans is None or df_items_trans.empty:
    try:
      ws_ti = get_worksheet_fn("TrItems")
      data_ti = ws_ti.get_all_records()
      df_items_trans = pd.DataFrame(data_ti) if data_ti else pd.DataFrame()
      st.session_state["df_tr_items"] = df_items_trans
    except Exception as e:
      st.error(f"Σφάλμα φόρτωσης TrItems: {e}")
      return

  if df_items_trans.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Ρούχα.")
    return

  df_items_trans.columns = [str(c).strip() for c in df_items_trans.columns]

  if "Status" in df_items_trans.columns:
    df_delivered = df_items_trans[
        df_items_trans["Status"].astype(str).str.strip().str.lower()
        == "παραδόθηκε"
    ].copy()
  else:
    df_delivered = pd.DataFrame()

  if df_delivered.empty:
    st.info("Δεν υπάρχουν παραδομένα ρούχα.")
    return

  cust_phone_map = _build_cust_phone_map(df_customers)

  search_options = ["-- Όλοι οι Πελάτες --"]
  unique_customers = set()
  for _, row in df_delivered.iterrows():
    c_name = str(row.get("CustomerName", "")).strip()
    phone_show = cust_phone_map.get(c_name, "").strip()
    if c_name:
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      unique_customers.add(display_str)
  search_options.extend(sorted(list(unique_customers)))

  search_selection = st.selectbox(
      "🔎 Αναζήτηση Πελάτη (Πληκτρολογήστε όνομα ή τηλέφωνο):",
      options=search_options,
      index=0,
      key="search_del_items_selectbox",
  )

  if search_selection != "-- Όλοι οι Πελάτες --":
    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection
    df_filtered = df_delivered[df_delivered.apply(match_selected, axis=1)]
  else:
    df_filtered = df_delivered

  if df_filtered.empty:
    st.warning("⚠️ Δεν βρέθηκαν παραδομένες εγγραφές.")
    return

  total_pages = max(1, math.ceil(len(df_filtered) / PAGE_SIZE))
  c_p1, c_p2 = st.columns([1.2, 3.8])
  with c_p1:
    selected_page = _render_page_select(total_pages, key_prefix="del_items")
  df_page, total, _, start_idx, end_idx = _get_page_slice(
      df_filtered,
      page_size=PAGE_SIZE,
      key_prefix="del_items",
      page_override=selected_page,
  )
  with c_p2:
    st.markdown(
        f"<div style='padding-top:32px;font-size:12px;'>"
        f"<b>{total}</b> εγγραφές · <b>{start_idx + 1}–{end_idx}</b></div>",
        unsafe_allow_html=True,
    )

  ws = get_worksheet_fn("TrItems")

  for idx, row in df_page.iterrows():
    tr_id = str(row.get("TransactionID", ""))
    c_name = row.get("CustomerName", "Άγνωστος")
    phone_show = cust_phone_map.get(c_name, "-")
    place_val = row.get("Place", row.get("Shelf", "-"))
    status_val = row.get("Status", "-")
    item_name = row.get("ItName", "")
    date_out = row.get("DateOut", "-")
    curr_pr = parse_price_safe(row.get("TotalPrice", 0.0))

    expander_label = _build_items_delivered_label(
        tr_id, c_name, phone_show, place_val, curr_pr, date_out, item_name
    )

    with st.expander(expander_label):
      col1, col2, col3 = st.columns(3)
      with col1:
        new_place = st.text_input(
            "Ράφι / Θέση", value=str(place_val), key=f"d_plc_it_{tr_id}"
        )
      with col2:
        new_price = st.number_input(
            "Τιμή (€)", value=curr_pr, step=0.5, key=f"d_prc_it_{tr_id}"
        )
      with col3:
        curr_st = str(status_val).strip()
        new_st = st.selectbox(
            "Κατάσταση",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(curr_st)
            if curr_st in STATUS_OPTIONS
            else 0,
            key=f"d_st_it_{tr_id}",
        )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_di_{tr_id}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2
          cols = _get_cached_headers(ws, "TrItems")

          place_col_name = (
              "Place" if "Place" in cols else ("Shelf" if "Shelf" in cols else None)
          )
          if place_col_name:
            ws.update_cell(
                sheet_row, cols.index(place_col_name) + 1, new_place
            )
          if "TotalPrice" in cols:
            ws.update_cell(sheet_row, cols.index("TotalPrice") + 1, new_price)
          if "Status" in cols:
            ws.update_cell(sheet_row, cols.index("Status") + 1, new_st)
            if new_st != "Παραδόθηκε" and "DateOut" in cols:
              ws.update_cell(sheet_row, cols.index("DateOut") + 1, "")

          st.session_state["df_tr_items"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          _invalidate_headers_cache("TrItems")
          st.error(f"❌ Σφάλμα: {e}")


def render_item_loading_tab(df_customers, df_items, get_worksheet_fn):
  inject_imatio_styles()

  col_nav, _ = st.columns([1, 3])
  with col_nav:
    if st.button(
        "🏠 ΑΡΧΙΚΗ", key="back_home_load_items", use_container_width=True
    ):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  st.subheader("📥 Παραλαβή / Καταχώρηση Ρούχων")

  if df_customers is None or df_customers.empty:
    st.warning("⚠️ Δεν βρέθηκαν πελάτες.")
    return

  df_cust = df_customers.copy()
  df_cust.columns = [str(c).strip() for c in df_cust.columns]
  name_col = next(
      (c for c in ["CuName", "Name", "CustomerName"] if c in df_cust.columns),
      None,
  )
  if not name_col:
    st.error("❌ Δεν βρέθηκε στήλη ονόματος πελάτη.")
    return

  cust_choices = ["-- Επιλέξτε Πελάτη --"] + sorted(
      df_cust[name_col].dropna().astype(str).str.strip().unique().tolist()
  )

  item_choices = ["-- Επιλέξτε Είδος --"]
  price_map = {}
  if df_items is not None and not df_items.empty:
    df_it = df_items.copy()
    df_it.columns = [str(c).strip() for c in df_it.columns]
    col_name_key = next(
        (ik for ik in ["ItName", "Name", "ItemName"] if ik in df_it.columns),
        None,
    )
    col_cat_key = next(
        (
            ck
            for ck in ["Category", "CAT", "CategoryName"]
            if ck in df_it.columns
        ),
        None,
    )
    if col_name_key:
      sub_it = df_it
      if col_cat_key:
        only_clothes = df_it[
            df_it[col_cat_key].astype(str).str.strip().str.lower() != "χαλιά"
        ]
        if not only_clothes.empty:
          sub_it = only_clothes
      names = sorted(
          sub_it[col_name_key].dropna().astype(str).str.strip().unique().tolist()
      )
      item_choices.extend(names)

      price_col = next(
          (
              c
              for c in ["Price", "UnitPrice", "TotalPrice", "Τιμή"]
              if c in df_it.columns
          ),
          None,
      )
      if price_col:
        for _, r in sub_it.iterrows():
          n = str(r.get(col_name_key, "")).strip()
          if n:
            price_map[n] = parse_price_safe(r.get(price_col, 0.0))

  with st.form("form_load_items", clear_on_submit=True):
    customer_name = st.selectbox("Πελάτης", cust_choices, index=0)
    c1, c2, c3 = st.columns(3)
    with c1:
      item_name = st.selectbox("Είδος", item_choices, index=0)
    with c2:
      qty = st.number_input("Τεμάχια", min_value=1, step=1, value=1)
    with c3:
      place = st.text_input("Ράφι / Θέση", value="")

    c4, c5 = st.columns(2)
    with c4:
      unit_price = st.number_input(
          "Τιμή (€)", min_value=0.0, step=0.5, format="%.2f", value=0.0
      )
    with c5:
      status = st.selectbox("Κατάσταση", STATUS_OPTIONS[:-1], index=0)

    notes = st.text_input("Σημειώσεις", value="")
    submitted = st.form_submit_button(
        "💾 Καταχώρηση Παραλαβής", type="primary", use_container_width=True
    )

  if submitted:
    if customer_name == "-- Επιλέξτε Πελάτη --" or item_name == "-- Επιλέξτε Είδος --":
      st.error("❌ Επιλέξτε πελάτη και είδος.")
      return

    try:
      ws = get_worksheet_fn("TrItems")
      cols = _get_cached_headers(ws, "TrItems")
      existing_ids = ws.col_values(1)[1:]
      numeric_ids = []
      for x in existing_ids:
        try:
          numeric_ids.append(int(str(x).strip()))
        except Exception:
          pass
      next_id = (max(numeric_ids) + 1) if numeric_ids else 1

      final_price = (
          float(unit_price) * int(qty)
          if unit_price > 0
          else float(price_map.get(item_name, 0.0)) * int(qty)
      )
      now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

      row_dict = {
          "TransactionID": next_id,
          "CustomerName": customer_name,
          "ItName": item_name,
          "Qty": int(qty),
          "Place": place.strip(),
          "Shelf": place.strip(),
          "TotalPrice": round(final_price, 2),
          "Status": status,
          "DateIn": now_str,
          "DateOut": "",
          "Notes": notes.strip(),
      }

      if cols:
        new_row = [row_dict.get(c, "") for c in cols]
      else:
        new_row = [
            next_id,
            customer_name,
            item_name,
            int(qty),
            place.strip(),
            round(final_price, 2),
            status,
            now_str,
            "",
            notes.strip(),
        ]

      ws.append_row(new_row, value_input_option="USER_ENTERED")
      st.session_state["df_tr_items"] = pd.DataFrame(ws.get_all_records())
      st.success(f"✅ Καταχωρήθηκε #{next_id} ({customer_name} — {item_name}).")
      st.rerun()
    except Exception as e:
      _invalidate_headers_cache("TrItems")
      st.error(f"❌ Σφάλμα καταχώρησης: {e}")
