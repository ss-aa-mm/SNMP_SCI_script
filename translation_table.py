import random
import string
from datetime import datetime, timedelta

from strenum import StrEnum
from typing import Dict, NamedTuple, Union, Protocol, Optional, List, runtime_checkable, TypeVar, Callable


class HttpMethod(StrEnum):
    GET = "GET"
    POST = "POST"


class AttributeNature(StrEnum):
    GENERIC = "generic"
    USER_ID = "user_id"
    PET_ID = "pet_id"
    PHONE = "phone"
    PET = "pet"
    PAST_DATE = "past_date"
    FUTURE_DATE = "future_date"


@runtime_checkable
class TaggedComponent(Protocol):
    sig: List[AttributeNature]


class LocationProtocol(TaggedComponent, Protocol):
    def __call__(self, *args: Union[int, str]) -> str: ...


class FormProtocol(TaggedComponent, Protocol):
    def __call__(self, *args: Union[int, str]) -> Dict[str, str]: ...


class Endpoint(NamedTuple):
    method: HttpMethod
    location: Union[str, LocationProtocol]
    form_data: Optional[FormProtocol] = None


T = TypeVar("T", bound=Callable)


def tag(nature: List[AttributeNature], func: T) -> T:
    setattr(func, "sig", nature)
    return func


endpoint_map: Dict[str, Endpoint] = {
    "LoadHomepage": Endpoint(HttpMethod.GET, ""),
    "CheckVets": Endpoint(HttpMethod.GET, "vets.html"),
    "LoadOwnersSearch": Endpoint(HttpMethod.GET, "owners/find"),
    "LoadOwnerProfile": Endpoint(HttpMethod.GET, tag([AttributeNature.USER_ID], lambda user_id: f"owners/{user_id}")),
    "AddOwner": Endpoint(HttpMethod.POST, "owners/new",
                         tag([AttributeNature.GENERIC] * 4 + [AttributeNature.PHONE],
                             lambda first_name, last_name, address, city, telephone: {
                             "firstName": first_name,
                             "lastName": last_name,
                             "address": address,
                             "city": city,
                             "telephone": telephone
                             })),
    "FindOwners": Endpoint(HttpMethod.GET,
                           tag([AttributeNature.GENERIC], lambda last_name: f"owners?lastName={last_name}")),
    "AddPet": Endpoint(HttpMethod.POST, tag([AttributeNature.USER_ID], lambda user_id: f"owners/{user_id}/pets/new"),
                       tag([AttributeNature.GENERIC, AttributeNature.PAST_DATE, AttributeNature.PET],
                           lambda name, birth_date, pet_type: {
                           "name": name,
                           "birthDate": birth_date,
                           "type": pet_type
                       })),
    "AddVisit": Endpoint(HttpMethod.POST, tag([AttributeNature.USER_ID, AttributeNature.PET_ID],
                                              lambda user_id, pet_id: f"owners/{user_id}/pets/{pet_id}/visits/new"),
                         tag([AttributeNature.FUTURE_DATE, AttributeNature.GENERIC],
                             lambda visit_date, description: {
                             "date": visit_date,
                             "description": description
                         }))
}

DEFAULT_PET_MAP: Dict[int, List[int]] = {
    1: [1],
    2: [2],
    3: [3, 4],
    4: [5],
    5: [6],
    6: [7, 8],
    7: [9],
    8: [10],
    9: [11],
    10: [12, 13]
}
last_chosen_user_id: int = 1


def gen_random_arg(nature: AttributeNature) -> Union[str, int]:
    characters: str
    start_date: datetime
    global last_chosen_user_id
    if nature == AttributeNature.USER_ID:
        last_chosen_user_id = random.randint(1, len(DEFAULT_PET_MAP))
        return last_chosen_user_id
    elif nature == AttributeNature.PET_ID:
        return random.choice(DEFAULT_PET_MAP.get(last_chosen_user_id))
    elif nature == AttributeNature.PHONE:
        return ''.join(random.choices(string.digits, k=10))
    elif nature == AttributeNature.PET:
        return random.choice(["bird", "cat", "dog", "hamster", "lizard", "snake"])
    elif nature == AttributeNature.PAST_DATE:
        start_date = datetime.now()
        return (start_date - timedelta(days=random.randint(1, 30))).strftime("%Y-%m-%d")
    elif nature == AttributeNature.FUTURE_DATE:
        start_date = datetime.now()
        return (start_date + timedelta(days=random.randint(1, 30))).strftime("%Y-%m-%d")
    else:
        characters = string.ascii_lowercase + string.digits
        return ''.join(random.choices(characters, k=8))


def resolve(component: Union[None, str, LocationProtocol, FormProtocol]) -> Union[None, str, Dict[str, str]]:
    if hasattr(component, "sig"):
        return component(*[gen_random_arg(nat) for nat in component.sig])
    return component
