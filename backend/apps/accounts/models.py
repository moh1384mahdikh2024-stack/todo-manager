from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from apps.common.models import UUIDTimestampModel
from apps.accounts.validators import validate_timezone


# Create your models here.

class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Users must have an email address")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        if password is None:
            raise ValueError("Superuser must have a password.")
        return self.create_user(email, password, **extra_fields)


class User(UUIDTimestampModel, AbstractUser):
    class ThemeOptions(models.TextChoices):
        DARK = "dark", 'Dark'
        LIGHT = "light", 'Light'
        SYSTEM = "system", 'System'

    username = None
    email = models.EmailField(unique=True)
    is_email_verified = models.BooleanField(default=False)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def __str__(self):
        return self.email

    class Meta:
        db_table = "accounts_user"
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["created_at"]


class Profile(UUIDTimestampModel):
    class LanguagesOption(models.TextChoices):
        ENGLISH = "en", 'English'
        PERSIAN = 'fa', 'Persian'

    class ThemeOption(models.TextChoices):
        DARK = "dark", 'Dark'
        LIGHT = "light", 'Light'
        SYSTEM = "system", 'System'

    class PrimaryColorOption(models.TextChoices):
        RED = "red", 'Red'
        GREEN = "green", 'Green'
        BLUE = "blue", 'Blue'
        YELLOW = "yellow", 'Yellow'
        ORANGE = "orange", 'Orange'
        PURPLE = "purple", 'Purple'
        PINK = "pink", 'Pink'
        AQUA = "aqua", 'Aqua'
    class StartWeekdaysOption(models.IntegerChoices):
        MONDAY = 0, 'Monday'
        TUESDAY = 1, 'Tuesday'
        WEDNESDAY = 2, 'Wednesday'
        THURSDAY = 3, 'Thursday'
        FRIDAY = 4, 'Friday'
        SATURDAY = 5, 'Saturday'
        SUNDAY = 6, 'Sunday'


    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)
    display_name = models.CharField(max_length=255, blank=True, null=True)
    language = models.CharField(max_length=10, choices=LanguagesOption.choices, default=LanguagesOption.ENGLISH)
    theme = models.CharField(max_length=10, choices=ThemeOption.choices, default=ThemeOption.SYSTEM)
    primary_color = models.CharField(max_length=7, choices=PrimaryColorOption.choices,
                                     default=PrimaryColorOption.PURPLE)
    timezone = models.CharField(max_length=60, default='UTC', validators=[validate_timezone])
    start_weekday = models.PositiveSmallIntegerField(default=0, choices=StartWeekdaysOption.choices)

    def __str__(self):
        return self.display_name if self.display_name else self.user.get_full_name()

    class Meta:
        verbose_name = "Profile"
        verbose_name_plural = "Profiles"
        ordering = ["-created_at"]
        db_table = "accounts_profile"
