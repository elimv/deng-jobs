from dengbase.datadog_hook import DatadogHook
from tenacity import wait_none

from python.datadog.create_monitors_v2 import update_message


def test_update_message_is_not_retried_when_message_is_updated_successfully(mocker):
    new_message = "New test message"
    get_monitor_response = {"message": new_message}
    datadog_hook = DatadogHook()
    mocker.patch.object(datadog_hook, "update_monitor")
    mocker.patch.object(datadog_hook, "get_monitor", return_value=get_monitor_response)

    update_message(monitor_id=1, new_message=new_message, datadog_hook=datadog_hook)

    datadog_hook.update_monitor.assert_called_once()


def test_update_message_retries_if_message_is_not_sucessfully_updated(mocker):
    new_message = "New test message"
    get_monitor_response = {"message": new_message}
    bad_get_monitor_response = {"message": "old message"}

    responses = [bad_get_monitor_response, get_monitor_response]

    datadog_hook = DatadogHook()
    mocker.patch.object(datadog_hook, "update_monitor")
    mocker.patch.object(datadog_hook, "get_monitor", side_effect=responses)

    mocker.patch.object(update_message.retry, "wait", wait_none())

    update_message(monitor_id=1, new_message=new_message, datadog_hook=datadog_hook)

    assert datadog_hook.update_monitor.call_count == len(responses)
