# Task: fix slugify()

## 1. Deliver
`slugify.py`, edited in place.

## 2. Inputs and conventions
Read only `slugify.py`. Python 3 standard library only.

## 3. Spec
- Accents are dropped, not the letter: `Crème Brûlée` gives `creme-brulee` (now: `cr-me-br-l-e`).
- With `max_len`, the result is never longer than `max_len` and never ends in `-`:
  `slugify("hello big world", 10)` gives `hello-big` (now: `hello-big-`).

## 4. Must not change
The function signature, and results for plain ASCII input without `max_len`.

## 5. Yours to decide
How to implement it.

## 6. Self-check
`python3 -m py_compile slugify.py`, plus the two examples above.

## 7. Delivery format
Cause:
Changed:
Not done / unsure:
