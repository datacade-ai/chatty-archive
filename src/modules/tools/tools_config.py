from src.modules.tools.custom_tools.shopify import ShopifyTools
from src.modules.tools.custom_tools.freshdesk import FreshdeskTools
from src.modules.tools.custom_tools.calendly import CalendlyTools
from src.modules.tools.custom_tools.zendesk import ZendeskTools
from src.modules.tools.custom_tools.google_sheets import GoogleSheetsTools
from src.modules.tools.custom_tools.shopify_public import ShopifyPublicTool
from pydantic import BaseModel

TOOLS_MAPPER = {
    "find_products_by_title": ShopifyTools.find_products_by_title,
    "get_product_variants": ShopifyTools.get_product_variants,
    "find_order_by_id": ShopifyTools.find_order_by_id,
    "create_shopify_customer": ShopifyTools.create_shopify_customer,
    "find_customer_by_identifier": ShopifyTools.find_customer_by_identifier,
    "create_shopify_order": ShopifyTools.create_shopify_order,
    "create_shopify_draft_order": ShopifyTools.create_shopify_draft_order,
    "find_orders_by_customer": ShopifyTools.find_orders_by_customer,
    "create_ticket": FreshdeskTools.create_ticket,
    "get_event_types": CalendlyTools.get_event_types,
    "get_available_slots": CalendlyTools.get_available_slots,
    "create_ticket_zendesk": ZendeskTools.create_ticket,
    "append_row": GoogleSheetsTools.append_row,
    "search_products": ShopifyTools.find_products_by_title,
    "create_cart_link": ShopifyPublicTool.create_cart_link,
    "search_shop_policies_and_faqs": ShopifyPublicTool.search_shop_policies_and_faqs,
    "list_collections": ShopifyPublicTool.list_collections,
}

App_Mapper = {
    "shopify": "shopify-api-key",
    "freshdesk":"freshdesk",
    "calendly":"calendly",
    "zendesk":"zendesk",
    "google-sheets":"google-sheet"
}

class AppConnection(BaseModel):
    app_name: str
    agent_id: str
    organization_id: str

class DisconnectApp(BaseModel):
    app_name: str
    connection_id: str
