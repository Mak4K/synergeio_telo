from .auth_service import (
    authenticate,
    create_user,
    get_settings,
    list_mechanics,
    list_users,
    require_role,
    update_settings,
    update_user,
)
from .customer_vehicle_service import (
    add_note,
    anonymize_customer,
    create_customer,
    create_vehicle,
    delete_note,
    finalize_note,
    get_customer,
    get_odometer_history,
    get_vehicle,
    list_customers,
    list_notes,
    list_vehicles,
    update_customer,
    update_note,
    update_vehicle,
)
from .parts_templates_service import (
    create_part,
    create_template,
    delete_part,
    delete_template,
    get_template,
    list_parts,
    list_templates,
    update_part,
    update_template,
)
from .workorder_service import (
    add_or_update_part,
    apply_template,
    attach_photo,
    close_work_order,
    delete_photo,
    get_work_order,
    list_work_orders,
    open_work_order,
    remove_part,
    update_work_order_technical,
)
from .csv_import_service import ImportReport, import_spare_parts_csv
from .search_service import search_records
from .pdf_email_service import (
    generate_customer_pdf,
    generate_search_results_pdf,
    generate_vehicle_pdf,
    generate_work_order_pdf,
    send_work_order_email_mock,
)

__all__ = [
    "authenticate", "create_user", "get_settings", "list_mechanics", "list_users",
    "require_role", "update_settings", "update_user",
    "add_note", "anonymize_customer", "create_customer", "create_vehicle",
    "delete_note", "finalize_note", "get_customer", "get_odometer_history",
    "get_vehicle", "list_customers", "list_notes", "list_vehicles",
    "update_customer", "update_note", "update_vehicle",
    "create_part", "create_template", "delete_part", "delete_template",
    "get_template", "list_parts", "list_templates", "update_part", "update_template",
    "add_or_update_part", "apply_template", "attach_photo", "close_work_order",
    "delete_photo", "get_work_order", "list_work_orders", "open_work_order",
    "remove_part", "update_work_order_technical",
    "ImportReport", "import_spare_parts_csv",
    "search_records",
    "generate_customer_pdf", "generate_search_results_pdf",
    "generate_vehicle_pdf", "generate_work_order_pdf", "send_work_order_email_mock",
]
