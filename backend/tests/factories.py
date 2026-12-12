import factory

from apps.accounts.models import User
from apps.circles.models import Circle, Membership


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    phone = factory.Sequence(lambda n: f"+98912{n:07d}")
    display_name = factory.Faker("first_name")


class CircleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Circle
        skip_postgeneration_save = True

    name = factory.Faker("word")
    created_by = factory.SubFactory(UserFactory)

    @factory.post_generation
    def owner_membership(self, create: bool, extracted: object, **kw: object) -> None:
        if create:
            Membership.objects.create(circle=self, user=self.created_by, role=Membership.Role.OWNER)
