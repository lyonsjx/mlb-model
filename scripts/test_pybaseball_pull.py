from pybaseball import statcast

# Small test pull so we can confirm pybaseball works before saving anything.
df = statcast(start_dt="2025-04-01", end_dt="2025-04-01")

print("pybaseball pull worked.")
print(f"Rows pulled: {len(df)}")
print()
print(df.head())
print()
print(df.columns.tolist())