from getpass import getpass
from auth import create_user

name = input("Username (customer ID, or a name for an agent): ")
role = input("Role (customer/agent): ").strip().lower()
create_user(name, role, getpass("Password (8+ characters): "))
print("Account saved.")