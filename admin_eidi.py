from datetime import datetime
import pandas as pd
import streamlit as st

STATUS_OPTIONS = [
    "Πλύσιμο",
    "Φύλαξη",
    "Πλύσιμο & Φύλαξη",
    "Έτοιμο",
    "Παραδόθηκε",
]

# --- CSS ΓΙΑ ΤΑ ΚΟΥΜΠΙΑ & ΤΑ ΚΟΥΤΑΚΙΑ ΣΤΗΝ ΚΕΦΑΛΙΔΑ ΤΟΥ EXPANDER ---
st.markdown(
    """
    <style>
        .stButton > button {
            background-color: #36456b !important;
            color: #ffffff !important;
            border-radius: 8px !important;
            border: none !important;
            font-weight: 500 !important;
            height: 42px !important;
        }
        .stButton > button:hover {
            background-color: #28334f !important;
        }
        div[data-testid="stExpander"] summary {
            display: flex !important;
            align-items: center !important;
            flex-wrap: wrap !important;
            gap: 6px !important;
            padding-top: 8px !important;
            padding-bottom: 8px !important;
        }
        div[data-testid="stExpander"] summary code {
            background-color: #2b2d38 !important;
            color: #f3f4f6 !important;
            border: 1px solid #4b5563 !important;
            border-radius: 8px !important;
            padding: 3px 9px !important;
            margin: 2px 3px !important;
            font-family: inherit !important;
            font-size: 13px !important;
            font-weight: 500 !important;
            white-space: nowrap !important;
        }
        /* Κόκκινο pill όταν η τιμή είναι 0 (σε browsers που υποστηρίζουν :has) */
        div[data-testid="stExpander"] summary code:has(span.imatio-zero-price),
        div[data-testid="stExpander"] summary code[data-price-zero="true"] {
            background-color: #5c1d24 !important;
            border-color: #ef4444 !important;
            color: #fee2e2 !important;
            font-weight: 700 !important;
        }
    </style>
""",
    unsafe_allow_html=True,
)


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
  prefix = "🔵 [ΕΤΟΙΜΟ]" if is_etoimo else "📌"
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Barcode: {_clean_pill_text(code_val)}`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
      _price_pill(price_val),
      f"`Κατάσταση: {_clean_pill_text(status_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  return f"{prefix} " + " ".join(pills)


def _build_xalia_delivered_label(
    tr_id, c_name, phone_show, code_val, price_val, date_out, item_name
):
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Barcode: {_clean_pill_text(code_val)}`",
      _price_pill(price_val),
      f"`Παράδοση: {_clean_pill_text(date_out)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  return "✅ " + " ".join(pills)


def _build_items_active_label(
    tr_id, c_name, phone_show, place_val, price_val, status_val, item_name
):
  is_etoimo = str(status_val).strip().lower() == "έτοιμο"
  prefix = "🔵 [ΕΤΟΙΜΟ]" if is_etoimo else "📌"
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
      _price_pill(price_val),
      f"`Κατάσταση: {_clean_pill_text(status_val)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  return f"{prefix} " + " ".join(pills)


def _build_items_delivered_label(
    tr_id, c_name, phone_show, place_val, price_val, date_out, item_name
):
  pills = [
      f"`ID: #{_clean_pill_text(tr_id)}`",
      f"`{_clean_pill_text(c_name)} ({_clean_pill_text(phone_show)})`",
      f"`Θέση: {_clean_pill_text(place_val)}`",
      _price_pill(price_val),
      f"`Παράδοση: {_clean_pill_text(date_out)}`",
  ]
  if str(item_name).strip():
    pills.append(f"`{_clean_pill_text(item_name)}`")
  return "✅ " + " ".join(pills)


# --- ΒΟΗΘΗΤΙΚΗ ΣΥΝΑΡΤΗΣΗ ΓΙΑ ΑΣΦΑΛΗ ΑΝΑΓΝΩΣΗ ΤΙΜΩΝ ---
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
  except:
    return 0.0


# --- 1. ΤΡΟΠΟΠΟΙΗΣΗ ΧΑΛΙΩΝ (TrXalia - Ενεργές + Φίλτρα) ---
def render_edit_xalia_tab(df_xalia, df_customers, df_items, get_worksheet_fn):
  col_nav, col_space = st.columns([1, 2])
  with col_nav:
    if st.button("🏠 ΑΡΧΙΚΗ", key="back_home_xalia", use_container_width=True):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_xalia.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Χαλιά.")
    return

  df_active = df_xalia[
      df_xalia["Status"].astype(str).str.strip().str.lower() != "παραδόθηκε"
  ].copy()

  if not df_items.empty:
    df_items.columns = df_items.columns.str.strip()
    col_name_key = next(
        (ik for ik in ["ItName", "Name", "ItemName"] if ik in df_items.columns),
        None,
    )
    col_cat_key = next(
        (
            ck
            for ck in ["Category", "CAT", "CategoryName"]
            if ck in df_items.columns
        ),
        None,
    )

    if col_name_key and col_cat_key:
      xalia_items_list = (
          df_items[
              df_items[col_cat_key].astype(str).str.strip().str.lower()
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

  cust_phone_map = {}
  if not df_customers.empty:
    df_cust_copy = df_customers.copy()
    df_cust_copy.columns = df_cust_copy.columns.str.strip()
    c_name_col = next(
        (
            c
            for c in ["CuName", "Name", "CustomerName"]
            if c in df_cust_copy.columns
        ),
        None,
    )

    if c_name_col:
      for _, c_row in df_cust_copy.iterrows():
        cust_name = str(c_row[c_name_col]).strip()
        phones = []
        for p_col in [
            "CuMobile",
            "CuPhone",
            "Mobile",
            "Phone",
            "TEL",
            "Τηλέφωνο",
        ]:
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

  # --- ΦΙΛΤΡΑ: ΤΙΜΗ / ΗΜΕΡΟΜΗΝΙΑ ΠΑΡΑΛΑΒΗΣ / ΚΑΤΑΣΤΑΣΗ ---
  col_f1, col_f2, col_f3 = st.columns(3)

  with col_f1:
    price_filter = st.selectbox(
        "💶 Τιμή",
        ["Όλες", "Τιμή 0€", "Τιμή > 0€"],
        index=0,
        key="flt_price_xalia",
    )

  with col_f2:
    date_filter = st.selectbox(
        "📅 Ημερομηνία Παραλαβής",
        ["Όλες", "Σημερινή"],
        index=0,
        key="flt_date_xalia",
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

  with col_f3:
    status_filter = st.selectbox(
        "📌 Κατάσταση",
        ["Όλες"] + available_statuses,
        index=0,
        key="flt_status_xalia",
    )

  df_filtered = df_active.copy()

  # 1. Φίλτρο Πελάτη
  if search_selection != "-- Όλοι οι Πελάτες --":

    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection

    df_filtered = df_filtered[df_filtered.apply(match_selected, axis=1)]

  # 2. Φίλτρο Τιμής (0€ ή > 0€)
  if price_filter != "Όλες" and not df_filtered.empty:
    prices_series = df_filtered.get(
        "TotalPrice", pd.Series(0.0, index=df_filtered.index)
    ).apply(parse_price_safe)
    if price_filter == "Τιμή 0€":
      df_filtered = df_filtered[prices_series == 0.0]
    elif price_filter == "Τιμή > 0€":
      df_filtered = df_filtered[prices_series > 0.0]

  # 3. Φίλτρο Ημερομηνίας Παραλαβής (Σημερινή ή Όλες)
  if date_filter == "Σημερινή" and not df_filtered.empty:
    if date_col:
      today_iso = datetime.now().strftime("%Y-%m-%d")
      today_gr = datetime.now().strftime("%d/%m/%Y")
      today_gr_short = today_gr
      try:
        today_gr_short = datetime.now().strftime("%#d/%#m/%Y")
      except:
        pass

      col_as_str = df_filtered[date_col].astype(str)
      mask_today = (
          col_as_str.str.contains(today_iso, case=False, na=False)
          | col_as_str.str.contains(today_gr, case=False, na=False)
          | col_as_str.str.contains(today_gr_short, case=False, na=False)
      )
      df_filtered = df_filtered[mask_today]
    else:
      st.warning(
          "⚠️ Δεν βρέθηκε στήλη ημερομηνίας παραλαβής στον πίνακα `TrXalia`."
      )

  # 4. Φίλτρο Κατάστασης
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

  st.write(f"Βρέθηκαν **{len(df_filtered)}** ενεργές εγγραφές:")
  ws = get_worksheet_fn("TrXalia")

  for idx, row in df_filtered.iterrows():
    tr_id = str(row["TransactionID"])
    c_name = row.get("CustomerName", "Άγνωστος")
    code_val = str(row.get("Code", "-"))
    place_val = row.get("Place", row.get("Shelf", "-"))
    status_val = row.get("Status", "-")
    item_name = row.get("ItName", "")
    phone_show = cust_phone_map.get(c_name, "-")

    price_val = parse_price_safe(row.get("TotalPrice", 0.0))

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
      col1, col2, col3, col4, col5 = st.columns(5)

      with col1:
        new_len = st.text_input(
            "Μήκος (m)", value=str(row.get("Length", "")), key=f"len_{tr_id}_{idx}"
        )
      with col2:
        new_hei = st.text_input(
            "Ύψος (m)", value=str(row.get("Height", "")), key=f"hei_{tr_id}_{idx}"
        )
      with col3:
        new_place = st.text_input(
            "Θέση", value=str(place_val), key=f"plc_{tr_id}_{idx}"
        )
      with col4:
        new_price = st.number_input(
            "Τιμή (€)", value=price_val, step=1.0, key=f"prc_{tr_id}_{idx}"
        )
      with col5:
        curr_st = row.get("Status", STATUS_OPTIONS[0])
        new_st = st.selectbox(
            "Κατάσταση",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(curr_st)
            if curr_st in STATUS_OPTIONS
            else 0,
            key=f"st_x_{tr_id}_{idx}",
        )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_x_{tr_id}_{idx}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2
          cols = df_xalia.columns.tolist()

          if "Length" in cols:
            ws.update_cell(sheet_row, cols.index("Length") + 1, new_len)
          if "Height" in cols:
            ws.update_cell(sheet_row, cols.index("Height") + 1, new_hei)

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

          st.session_state["df_tr_xalia"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          st.error(f"❌ Σφάλμα: {e}")


# --- 1Β. ΠΑΡΑΔΟΜΕΝΑ ΧΑΛΙΑ (Με δυνατότητα διόρθωσης & επαναφοράς) ---
def render_delivered_xalia_tab(df_xalia, df_customers, get_worksheet_fn):
  col_nav, col_space = st.columns([1, 2])
  with col_nav:
    if st.button(
        "🏠 ΑΡΧΙΚΗ", key="back_home_del_xalia", use_container_width=True
    ):
      st.session_state["active_subview"] = "menu"
      st.rerun()

  if df_xalia.empty:
    st.info("Δεν βρέθηκαν εγγραφές στα Χαλιά.")
    return

  df_delivered = df_xalia[
      df_xalia["Status"].astype(str).str.strip().str.lower() == "παραδόθηκε"
  ].copy()

  if df_delivered.empty:
    st.info("Δεν υπάρχουν παραδομένα χαλιά.")
    return

  cust_phone_map = {}
  if not df_customers.empty:
    df_cust_copy = df_customers.copy()
    df_cust_copy.columns = df_cust_copy.columns.str.strip()
    c_name_col = next(
        (
            c
            for c in ["CuName", "Name", "CustomerName"]
            if c in df_cust_copy.columns
        ),
        None,
    )

    if c_name_col:
      for _, c_row in df_cust_copy.iterrows():
        cust_name = str(c_row[c_name_col]).strip()
        phones = []
        for p_col in [
            "CuMobile",
            "CuPhone",
            "Mobile",
            "Phone",
            "TEL",
            "Τηλέφωνο",
        ]:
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

  st.write(f"Βρέθηκαν **{len(df_filtered)}** παραδομένες εγγραφές χαλιών:")
  ws = get_worksheet_fn("TrXalia")

  for idx, row in df_filtered.iterrows():
    tr_id = str(row["TransactionID"])
    c_name = row.get("CustomerName", "Άγνωστος")
    code_val = str(row.get("Code", "-"))
    place_val = row.get("Place", row.get("Shelf", "-"))
    item_name = row.get("ItName", "")
    phone_show = cust_phone_map.get(c_name, "-")
    date_out = row.get("DateOut", "-")

    price_val = parse_price_safe(row.get("TotalPrice", 0.0))

    expander_label = _build_xalia_delivered_label(
        tr_id, c_name, phone_show, code_val, price_val, date_out, item_name
    )

    with st.expander(expander_label):
      col1, col2, col3, col4, col5 = st.columns(5)

      with col1:
        new_len = st.text_input(
            "Μήκος (m)",
            value=str(row.get("Length", "")),
            key=f"d_len_{tr_id}_{idx}",
        )
      with col2:
        new_hei = st.text_input(
            "Ύψος (m)",
            value=str(row.get("Height", "")),
            key=f"d_hei_{tr_id}_{idx}",
        )
      with col3:
        new_place = st.text_input(
            "Θέση", value=str(place_val), key=f"d_plc_{tr_id}_{idx}"
        )
      with col4:
        new_price = st.number_input(
            "Τιμή (€)", value=price_val, step=1.0, key=f"d_prc_{tr_id}_{idx}"
        )
      with col5:
        curr_st = row.get("Status", STATUS_OPTIONS[0])
        new_st = st.selectbox(
            "Κατάσταση",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(curr_st)
            if curr_st in STATUS_OPTIONS
            else 0,
            key=f"d_st_x_{tr_id}_{idx}",
        )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_dx_{tr_id}_{idx}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2
          cols = df_xalia.columns.tolist()

          if "Length" in cols:
            ws.update_cell(sheet_row, cols.index("Length") + 1, new_len)
          if "Height" in cols:
            ws.update_cell(sheet_row, cols.index("Height") + 1, new_hei)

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

          st.session_state["df_tr_xalia"] = pd.DataFrame(ws.get_all_records())
          st.success("✅ Επιτυχής ενημέρωση!")
          st.rerun()
        except Exception as e:
          st.error(f"❌ Σφάλμα: {e}")


# --- 2. ΤΡΟΠΟΠΟΙΗΣΗ ΡΟΥΧΩΝ / ΕΙΔΩΝ (TrItems - Ενεργές + Φίλτρα) ---
def render_edit_items_tab(df_items_trans, df_customers, get_worksheet_fn):
  col_nav, col_space = st.columns([1, 2])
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

  df_items_trans.columns = df_items_trans.columns.str.strip()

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

  cust_phone_map = {}
  if not df_customers.empty:
    df_cust_copy = df_customers.copy()
    df_cust_copy.columns = df_cust_copy.columns.str.strip()
    c_name_col = next(
        (
            c
            for c in ["CuName", "Name", "CustomerName"]
            if c in df_cust_copy.columns
        ),
        None,
    )

    if c_name_col:
      for _, c_row in df_cust_copy.iterrows():
        cust_name = str(c_row[c_name_col]).strip()
        phones = []
        for p_col in [
            "CuMobile",
            "CuPhone",
            "Mobile",
            "Phone",
            "TEL",
            "Τηλέφωνο",
        ]:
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

  # --- ΦΙΛΤΡΑ: ΤΙΜΗ / ΗΜΕΡΟΜΗΝΙΑ ΠΑΡΑΛΑΒΗΣ / ΚΑΤΑΣΤΑΣΗ ---
  col_f1, col_f2, col_f3 = st.columns(3)

  with col_f1:
    price_filter = st.selectbox(
        "💶 Τιμή",
        ["Όλες", "Τιμή 0€", "Τιμή > 0€"],
        index=0,
        key="flt_price_items",
    )

  with col_f2:
    date_filter = st.selectbox(
        "📅 Ημερομηνία Παραλαβής",
        ["Όλες", "Σημερινή"],
        index=0,
        key="flt_date_items",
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

  with col_f3:
    status_filter = st.selectbox(
        "📌 Κατάσταση",
        ["Όλες"] + available_statuses,
        index=0,
        key="flt_status_items",
    )

  df_filtered = df_active.copy()

  # 1. Φίλτρο Πελάτη
  if search_selection != "-- Όλοι οι Πελάτες --":

    def match_selected(row):
      c_name = str(row.get("CustomerName", "")).strip()
      phone_show = cust_phone_map.get(c_name, "").strip()
      display_str = f"{c_name} ({phone_show})" if phone_show else c_name
      return display_str == search_selection

    df_filtered = df_filtered[df_filtered.apply(match_selected, axis=1)]

  # 2. Φίλτρο Τιμής (0€ ή > 0€)
  if price_filter != "Όλες" and not df_filtered.empty:
    prices_series = df_filtered.get(
        "TotalPrice", pd.Series(0.0, index=df_filtered.index)
    ).apply(parse_price_safe)
    if price_filter == "Τιμή 0€":
      df_filtered = df_filtered[prices_series == 0.0]
    elif price_filter == "Τιμή > 0€":
      df_filtered = df_filtered[prices_series > 0.0]

  # 3. Φίλτρο Ημερομηνίας Παραλαβής (Σημερινή ή Όλες)
  if date_filter == "Σημερινή" and not df_filtered.empty:
    if date_col:
      today_iso = datetime.now().strftime("%Y-%m-%d")
      today_gr = datetime.now().strftime("%d/%m/%Y")
      today_gr_short = today_gr
      try:
        today_gr_short = datetime.now().strftime("%#d/%#m/%Y")
      except:
        pass

      col_as_str = df_filtered[date_col].astype(str)
      mask_today = (
          col_as_str.str.contains(today_iso, case=False, na=False)
          | col_as_str.str.contains(today_gr, case=False, na=False)
          | col_as_str.str.contains(today_gr_short, case=False, na=False)
      )
      df_filtered = df_filtered[mask_today]
    else:
      st.warning(
          "⚠️ Δεν βρέθηκε στήλη ημερομηνίας παραλαβής στον πίνακα `TrItems`."
      )

  # 4. Φίλτρο Κατάστασης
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

  st.write(f"Βρέθηκαν **{len(df_filtered)}** ενεργές εγγραφές:")
  ws = get_worksheet_fn("TrItems")

  for idx, row in df_filtered.iterrows():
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
            "Ράφι / Θέση", value=str(place_val), key=f"plc_it_{tr_id}_{idx}"
        )
      with col2:
        new_price = st.number_input(
            "Τιμή (€)", value=curr_pr, step=0.5, key=f"prc_it_{tr_id}_{idx}"
        )
      with col3:
        curr_st = str(status_val).strip()
        new_st = st.selectbox(
            "Κατάσταση",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(curr_st)
            if curr_st in STATUS_OPTIONS
            else 0,
            key=f"st_it_{tr_id}_{idx}",
        )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_it_{tr_id}_{idx}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2
          cols = [c.strip() for c in ws.row_values(1)]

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
          st.error(f"❌ Σφάλμα: {e}")


# --- 2Β. ΠΑΡΑΔΟΜΕΝΑ ΡΟΥΧΑ (Με δυνατότητα διόρθωσης & επαναφοράς) ---
def render_delivered_items_tab(df_items_trans, df_customers, get_worksheet_fn):
  col_nav, col_space = st.columns([1, 2])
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

  df_items_trans.columns = df_items_trans.columns.str.strip()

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

  cust_phone_map = {}
  if not df_customers.empty:
    df_cust_copy = df_customers.copy()
    df_cust_copy.columns = df_cust_copy.columns.str.strip()
    c_name_col = next(
        (
            c
            for c in ["CuName", "Name", "CustomerName"]
            if c in df_cust_copy.columns
        ),
        None,
    )

    if c_name_col:
      for _, c_row in df_cust_copy.iterrows():
        cust_name = str(c_row[c_name_col]).strip()
        phones = []
        for p_col in [
            "CuMobile",
            "CuPhone",
            "Mobile",
            "Phone",
            "TEL",
            "Τηλέφωνο",
        ]:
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

  st.write(f"Βρέθηκαν **{len(df_filtered)}** παραδομένες εγγραφές ρούχων:")
  ws = get_worksheet_fn("TrItems")

  for idx, row in df_filtered.iterrows():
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
            "Ράφι / Θέση", value=str(place_val), key=f"d_plc_it_{tr_id}_{idx}"
        )
      with col2:
        new_price = st.number_input(
            "Τιμή (€)", value=curr_pr, step=0.5, key=f"d_prc_it_{tr_id}_{idx}"
        )
      with col3:
        curr_st = str(status_val).strip()
        new_st = st.selectbox(
            "Κατάσταση",
            STATUS_OPTIONS,
            index=STATUS_OPTIONS.index(curr_st)
            if curr_st in STATUS_OPTIONS
            else 0,
            key=f"d_st_it_{tr_id}_{idx}",
        )

      if st.button(
          "💾 Αποθήκευση Αλλαγών",
          key=f"btn_save_di_{tr_id}_{idx}",
          type="primary",
          use_container_width=True,
      ):
        try:
          id_col = [str(x) for x in ws.col_values(1)]
          sheet_row = id_col.index(tr_id) + 1 if tr_id in id_col else idx + 2
          cols = [c.strip() for c in ws.row_values(1)]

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
          st.error(f"❌ Σφάλμα: {e}")


# --- 3. ΚΑΤΑΧΩΡΗΣΗ ΡΟΥΧΩΝ / ΕΙΔΩΝ ---
def render_item_loading_tab(df_customers, df_items, get_worksheet_fn):
  if df_customers.empty:
    st.warning("⚠️ Δεν βρέθηκαν πελάτες.")
    return

  name_col = "CuName" if "CuName" in df_customers.columns else "Name"
  cust_choices = ["-- Επιλέξτε Πελάτη --"] + df_customers[
      name_col
  ].dropna().tolist()

  item_choices = ["-- Επιλέξτε Είδος --"]
  if not df_items.empty:
    df_items.columns = df_items.columns.str.strip()
    col_name_key = next(
        (ik for ik in ["ItName", "Name", "ItemName"] if ik in df_items.columns),
        None,
    )
    if col_name_key:
      item_choices.extend(
          sorted(df_items[col_name_key].dropna().astype(str).unique().tolist())
      )
