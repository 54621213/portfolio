-- Next calendar day through day 90. Last day in sample 2011-12-09.
WITH dates AS (SELECT customer_id,date(invoice_date) dt, min(date(invoice_date)) OVER(PARTITION BY customer_id) firstd FROM order_lines WHERE customer_id IS NOT NULL),
 userlevel AS (SELECT customer_id,max(dt>firstd AND dt<=date(firstd,'+90 days')) back90 FROM dates WHERE firstd<='2011-09-10' GROUP BY customer_id)
 SELECT count(*),sum(back90),round(100.0*avg(back90),2) FROM userlevel;
