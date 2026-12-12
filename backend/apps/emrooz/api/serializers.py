from rest_framework import serializers

from apps.ledger.api.serializers import BudgetRowSerializer


class JalaliSerializer(serializers.Serializer[None]):
    year = serializers.IntegerField()
    month = serializers.IntegerField()
    day = serializers.IntegerField()
    month_name = serializers.CharField()


class RecurringDueSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    description = serializers.CharField()
    amount = serializers.IntegerField()
    next_due = serializers.DateField()


class TodayMoneySerializer(serializers.Serializer[None]):
    balance = serializers.IntegerField(help_text="My net position in Rials: + owed to me, - I owe")
    to_confirm = serializers.IntegerField(help_text="Settlements waiting for my confirmation")
    recurring_due = RecurringDueSerializer(many=True)
    budgets = BudgetRowSerializer(many=True, help_text="This month's budgets at 80 % or more")


class TodayMealSerializer(serializers.Serializer[None]):
    meal = serializers.CharField()
    title = serializers.CharField()
    servings = serializers.IntegerField()


class TodayExpiringSerializer(serializers.Serializer[None]):
    name = serializers.CharField()
    days_left = serializers.IntegerField()
    mine = serializers.BooleanField()


class TodaySuggestionSerializer(serializers.Serializer[None]):
    recipe = serializers.UUIDField()
    title = serializers.CharField()
    servings = serializers.IntegerField()
    missing = serializers.ListField(child=serializers.CharField())
    missing_cost = serializers.IntegerField(
        help_text="Rials to buy what is missing, at today's prices"
    )
    uses_expiring = serializers.ListField(child=serializers.CharField())


class TodayCookSerializer(serializers.Serializer[None]):
    suggestion = TodaySuggestionSerializer(
        allow_null=True, help_text="Tonight's dinner idea; null once dinner is planned"
    )
    meals = TodayMealSerializer(many=True)
    expiring = TodayExpiringSerializer(many=True)


class TodayTripItemSerializer(serializers.Serializer[None]):
    time = serializers.TimeField(allow_null=True)
    title = serializers.CharField()
    place = serializers.CharField()


class TodayTripSerializer(serializers.Serializer[None]):
    kind = serializers.ChoiceField(["active", "upcoming"])
    id = serializers.UUIDField()
    title = serializers.CharField()
    day_number = serializers.IntegerField(required=False)
    days_total = serializers.IntegerField(required=False)
    days_to_go = serializers.IntegerField(required=False)
    items = TodayTripItemSerializer(many=True)


class LunarSerializer(serializers.Serializer[None]):
    name = serializers.CharField()
    likely_holiday = serializers.BooleanField(
        help_text="Usually an official day off, but estimated: the real announcement decides"
    )


class PrayerSerializer(serializers.Serializer[None]):
    fajr = serializers.CharField(help_text="HH:MM, local time")
    sunrise = serializers.CharField()
    dhuhr = serializers.CharField()
    sunset = serializers.CharField()
    maghrib = serializers.CharField()
    midnight = serializers.CharField()
    method = serializers.CharField()


class TodaySerializer(serializers.Serializer[None]):
    date = serializers.DateField()
    jalali = JalaliSerializer()
    weekday = serializers.CharField()
    is_friday = serializers.BooleanField()
    is_holiday = serializers.BooleanField()
    occasions = serializers.ListField(child=serializers.CharField())
    lunar = LunarSerializer(many=True, help_text="Approximate hijri occasions (tabular calendar)")
    prayer = PrayerSerializer()
    calendar_note = serializers.CharField()
    money = TodayMoneySerializer()
    cook = TodayCookSerializer()
    trip = TodayTripSerializer(allow_null=True)


class WeatherSerializer(serializers.Serializer[None]):
    temp = serializers.FloatField()
    low = serializers.FloatField(allow_null=True)
    high = serializers.FloatField(allow_null=True)
    code = serializers.IntegerField(allow_null=True, help_text="WMO weather code")
    aqi = serializers.IntegerField(allow_null=True, help_text="US AQI")


class WeatherResponseSerializer(serializers.Serializer[None]):
    enabled = serializers.BooleanField()
    weather = WeatherSerializer(allow_null=True)
