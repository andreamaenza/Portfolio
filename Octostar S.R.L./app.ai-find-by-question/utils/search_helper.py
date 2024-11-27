import streamlit as st
import datetime as dt
import pandas as pd

from streamlit_octostar_utils.ontology.inheritance import is_child_concept

def filter_by_concept_type_widget(df, ontology, label="Values for ⭐️ Concept Type"):
    filtered_df = df
    concept_types = list(filtered_df['entity_type'].apply(lambda x: x[0]).unique())
    concept_types = st.multiselect(label, concept_types, format_func=lambda x: " ".join([w.capitalize() for w in x.split("_")]))    
    if concept_types:
        filtered_df = filtered_df[filtered_df['entity_type'].apply(lambda x: any(is_child_concept(x[0], concept, ontology) for concept in concept_types))]
    return filtered_df

def filter_by_datetime_widget(df, field_name, label="Timerange for 🕙 Date"):
    filtered_df = df
    col1, col2, col3, col4, col5 = st.columns([0.21, 0.21, 0.05, 0.21, 0.21])
    with col1:
        start_date_filter = st.date_input(
            label, value=(dt.datetime(2023, 5, 28, 0, 0)))
    with col2:
        start_time_filter = st.slider("Start Time", label_visibility="hidden",
            min_value=dt.time(00, 00), max_value=dt.time(23, 59), value=dt.time(10, 30))
    with col3:
        st.write("")
        st.write("")
        st.html('<div style="text-align: center"> to </div>')
    with col4:
        end_date_filter = st.date_input("End Date", label_visibility="hidden",
            value=(dt.datetime(2023, 5, 29, 0, 0)))
    with col5:
        end_time_filter = st.slider("End Time", label_visibility="hidden",
            min_value=dt.time(00, 00), max_value=dt.time(23, 59), value=dt.time(10, 30))
    start_dt = dt.datetime.combine(start_date_filter, start_time_filter)
    start_dt = pd.Timestamp(start_dt, tz='UTC')
    end_dt = dt.datetime.combine(end_date_filter, end_time_filter)
    end_dt = pd.Timestamp(end_dt, tz='UTC') 
    if not start_dt < end_dt:
        st.warning("End time must be >= than start time!")
    else:
        filtered_df = filtered_df[(filtered_df[field_name]>=start_dt)&(filtered_df[field_name]<=end_dt)]
    return filtered_df

def filter_by_string_lowcardinality_widget(df, field_name, label="Values for 🏷️ Label"):
    filtered_df = df
    possible_values = list(filtered_df[field_name].unique())
    selected_values = st.multiselect(label, possible_values)    
    if selected_values:
        filtered_df = filtered_df[filtered_df[field_name].isin(selected_values)]
    return filtered_df

def filter_by_string_regex_widget(df, field_name, label="Regex for 🏷️ Label"):
    filtered_df = df
    regex = st.text_input(label)
    if regex:
        filtered_df = filtered_df[filtered_df[field_name].str.contains(regex, na=False)]
    return filtered_df

def filter_by_answer_widget(df, field_name, label="Values for 🔴 Answer"):
    filtered_df = df
    possible_values = list(filtered_df[field_name].apply(lambda x: x['answer']).unique())
    selected_values = st.multiselect(label, possible_values)
    if selected_values:
        filtered_df = filtered_df[filtered_df[field_name].apply(lambda x: x['answer']).isin(selected_values)]
    return filtered_df