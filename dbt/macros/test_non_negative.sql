{% test non_negative(model, column_name) %}
-- Fails if any row has a value below zero
select * from {{ model }} where {{ column_name }} < 0
{% endtest %}
