"""Task #862 (FinLit AI plan A3-auto): the pipeline that writes the deep reports itself, by the plan's own techniques, with no outside AI.

The design is docs/finlit-ai/A3-AUTO.md. In short: every table, figure, list and number of a deep report is filled by CODE from the fact file
(`sections.skeleton`); a writer (our own open model on a free machine, plan F6) only writes the connecting prose of named slots, in which it may
not type a single digit: each figure it wants is a handle (`handles.Registry`) that code fills, so it can never invent a number.

    handles.py   the figures a writer may use, each traced to the fact file (value, written text, live figure mark, meaning)
    sections.py  the 17 sections as code-filled blocks and prose slots, and assemble(): skeleton + prose -> a deep report in the pack's shape
"""
