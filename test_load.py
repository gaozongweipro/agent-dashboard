import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import server
    print("Server module loaded OK")
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
