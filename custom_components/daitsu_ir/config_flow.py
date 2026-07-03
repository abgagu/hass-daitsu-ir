"""Config flow de Daitsu IR."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_FORMATO,
    CONF_NAME,
    CONF_REMOTE_ENTITY,
    DOMAIN,
    FORMATO_BROADLINK_B64,
    FORMATO_TUYA_RAW,
)

FORMATO_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[
            selector.SelectOptionDict(value=FORMATO_TUYA_RAW, label="Tuya RAW (raw:...)"),
            selector.SelectOptionDict(
                value=FORMATO_BROADLINK_B64, label="Broadlink Base64 (b64:...)"
            ),
        ],
        mode=selector.SelectSelectorMode.DROPDOWN,
    )
)

REMOTE_SELECTOR = selector.EntitySelector(selector.EntitySelectorConfig(domain="remote"))

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): selector.TextSelector(),
        vol.Required(CONF_REMOTE_ENTITY): REMOTE_SELECTOR,
        vol.Required(CONF_FORMATO, default=FORMATO_TUYA_RAW): FORMATO_SELECTOR,
    }
)


class DaitsuIrConfigFlow(ConfigFlow, domain=DOMAIN):
    """Alta de un AA Daitsu por IR."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Paso inicial: nombre, blaster remote y formato del codigo."""
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(slugify(user_input[CONF_NAME]))
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=user_input[CONF_NAME],
                data=user_input,
            )
        return self.async_show_form(
            step_id="user", data_schema=USER_SCHEMA, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> DaitsuIrOptionsFlow:
        """Devuelve el flujo de opciones."""
        return DaitsuIrOptionsFlow()


class DaitsuIrOptionsFlow(OptionsFlow):
    """Reconfiguracion de remote y formato (la base ya expone config_entry)."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Unico paso de opciones."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_REMOTE_ENTITY, default=current.get(CONF_REMOTE_ENTITY)
                ): REMOTE_SELECTOR,
                vol.Required(
                    CONF_FORMATO, default=current.get(CONF_FORMATO, FORMATO_TUYA_RAW)
                ): FORMATO_SELECTOR,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
