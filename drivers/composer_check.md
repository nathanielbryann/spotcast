# Composer check · 2027-01-02

- **gas** (medium confidence, direction flat, skew up): missing periods ['2027-01']; 2028-Q2: base 36.74 is -22% vs TTF reference 47.0; 2028-Q3: base 34.16 is -20% vs TTF reference 42.63; 2028-Q4: base 34.37 is -36% vs TTF reference 53.32
- **carbon** (medium confidence, direction flat, skew down): missing periods ['2027-01']
- **hydro** (low confidence, direction up, skew up): missing periods ['2027-01']
- **weather** (medium confidence, direction down, skew down): missing periods ['2027-01'] · composer edit: Accepted, including the faster solar growth in summer; the model's 12%/yr only grows the transmission-visible solar, so this partly corrects a model gap.
- **supply** (medium confidence, direction flat, skew up): missing periods ['2027-01']
- **flows** (low confidence, direction up, skew up): missing periods ['2027-01'] · composer edit: Accepted. December's +1.5 GW is not added to the base: the current-month nowcast already uses the last two weeks' imports.
- **demand** (medium confidence, direction up, skew balanced): missing periods ['2027-01']
- **stats** (medium confidence, direction up, skew up): missing periods ['2027-01']; only 4 sources with links
- **market** (medium confidence, direction flat, skew up): no flags
