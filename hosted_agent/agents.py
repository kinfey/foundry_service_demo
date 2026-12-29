"""Orchestrator + three subagents for McDonald's multi-city combo analysis."""
import json

from . import tools as T
from .harness_runtime import SubAgent, Tool, Trace, make_client

CITIES_SCHEMA = {"type": "object", "properties": {"cities": {"type": "array", "items": {"type": "string"}}}, "required": ["cities"]}


class Session:
    """Shared state across subagents so large JSON never has to be copied through the model."""

    def __init__(self):
        self.meals: dict[str, dict] = {}
        self.comparison: dict = {}
        self.trace = Trace()
        self.client = make_client()

    # -- subagent 1: meal finder -------------------------------------------------
    def meal_finder(self) -> SubAgent:
        def fetch(city: str, keyword: str = ""):
            data = T.get_city_meals(city, keyword)
            self.meals[city] = data
            return {"city": city, "store": data.get("store"), "meal_count": data.get("meal_count"),
                    "sample": [f"{m['name']} ¥{m['price']}" for m in data.get("meals", [])[:12]]}
        return SubAgent("meal_finder", (
            "你是麥當勞「套餐查找」子代理。對任務中提到的每個城市呼叫 fetch_city_meals，"
            "資料會存入共享狀態。完成後用繁體中文簡述每個城市選用的門店與找到的餐品數量，不要編造價格。"),
            [Tool("fetch_city_meals", "透過麥當勞 MCP 查詢某城市代表門店的餐品與價格(人民幣)",
                  {"type": "object", "properties": {"city": {"type": "string"}, "keyword": {"type": "string", "description": "可選：地標/商圈"}}, "required": ["city"]}, fetch)])

    # -- subagent 2: price comparer ----------------------------------------------
    def price_comparer(self) -> SubAgent:
        def compare():
            if len(self.meals) < 2:
                return {"error": "need meals for at least 2 cities; run meal_finder first"}
            self.comparison = T.compare_prices(self.meals)
            return {**self.comparison, "rows": self.comparison["rows"][:15]}
        return SubAgent("price_comparer", (
            "你是麥當勞「跨城市價格對比」子代理。呼叫 compare_city_prices 取得同名套餐的價差，"
            "再用繁體中文以 Markdown 表格輸出：套餐、各城市價格、最便宜城市、價差。"
            "只使用工具回傳的數字，並說明這是各城市單一代表門店的價格。"),
            [Tool("compare_city_prices", "比較共享狀態中各城市相同名稱套餐的價格", {"type": "object", "properties": {}}, compare)])

    # -- subagent 3: sales advisor -----------------------------------------------
    def sales_advisor(self) -> SubAgent:
        def coupons():
            return T.get_claimable_coupons()
        def store_coupons(city: str):
            s = (self.meals.get(city) or {}).get("store")
            return T.get_store_coupons(s["storeCode"]) if s else {"error": f"no store for {city}"}
        def comparison():
            return {**self.comparison, "rows": self.comparison.get("rows", [])[:15]} or {"error": "no comparison yet"}
        obj = {"type": "object", "properties": {}}
        return SubAgent("sales_advisor", (
            "你是麥當勞「銷售建議」子代理。根據價格對比結果，結合可領取優惠券與門店已有券(若有)，"
            "給出同一套餐的銷售/購買建議：哪個城市最划算、哪些券可與哪些套餐搭配、行動建議(最多5條)。"
            "若沒有可用券，必須明確說明『沒有查到可搭配的券』，不得捏造優惠。繁體中文。"),
            [Tool("get_price_comparison", "讀取價格對比結果", obj, comparison),
             Tool("get_claimable_coupons", "查詢今日可領取的麥麥省優惠券", obj, coupons),
             Tool("get_store_coupons", "查詢某城市代表門店已有的可用券",
                  {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}, store_coupons)])

    # -- orchestrator ---------------------------------------------------------------
    def run(self, question: str) -> dict:
        subs = {"meal_finder": self.meal_finder(), "price_comparer": self.price_comparer(), "sales_advisor": self.sales_advisor()}
        task_schema = {"type": "object", "properties": {"task": {"type": "string"}}, "required": ["task"]}

        def delegate(name):
            return lambda task: subs[name].run(task, self.client, self.trace)

        orchestrator = SubAgent("orchestrator", (
            "你是麥當勞多城市套餐分析的主代理，依序委派三個子代理：\n"
            "1) delegate_meal_finder：查找各城市套餐(任務中列出所有城市)\n"
            "2) delegate_price_comparer：比較相同套餐跨城市價格\n"
            "3) delegate_sales_advisor：結合優惠券給出銷售建議\n"
            "若使用者未指定城市，預設 上海、北京、廣州。委派任務只需寫明城市與目標；子代理有自己的 MCP 工具，不要要求它們查網路或自行假設資料。"
            "最後用繁體中文整合為：摘要、價格對比表、銷售建議。嚴禁編造任何優惠券或折扣金額：只能引用 sales_advisor 回報的真實券，沒有就明說沒有。"),
            [Tool("delegate_meal_finder", "委派子代理查找各城市套餐", task_schema, delegate("meal_finder")),
             Tool("delegate_price_comparer", "委派子代理做跨城市價格對比", task_schema, delegate("price_comparer")),
             Tool("delegate_sales_advisor", "委派子代理給出結合優惠券的銷售建議", task_schema, delegate("sales_advisor"))],
            max_turns=8)
        answer = orchestrator.run(question, self.client, self.trace)
        return {"answer": answer, "trace": self.trace.events, "tokens": self.trace.tokens,
                "cities": list(self.meals), "comparison": {**self.comparison, "rows": self.comparison.get("rows", [])[:15]}}
