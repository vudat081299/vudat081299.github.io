{# Like dq_rule, for any model: returns the rows where the SQL predicate `violation` is true. #}
{% test dq_rule_free(model, violation) %}
select * from {{ model }} where {{ violation }}
{% endtest %}
