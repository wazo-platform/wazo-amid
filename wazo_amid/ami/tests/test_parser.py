# Copyright 2012-2026 The Wazo Authors  (see the AUTHORS file)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import annotations

import textwrap
import unittest
from unittest.mock import Mock

from hamcrest import assert_that, contains_exactly, equal_to, has_entries, has_key, not_

from wazo_amid.ami.parser import parse_buffer, parse_command_response

MESSAGE_DELIMITER = b'\r\n\r\n'
EVENT_DELIMITER = b'Event: '
RESPONSE_DELIMITER = b'Response: '


class TestParser(unittest.TestCase):
    def setUp(self) -> None:
        self.mock_event_callback = Mock()
        self.mock_response_callback = Mock()

    def test_given_incomplete_message_when_parse_buffer_then_whole_buffer_returned(
        self,
    ) -> None:
        raw_buffer = b'incomplete'

        unparsed_buffer = parse_buffer(
            raw_buffer, self.mock_event_callback, self.mock_response_callback
        )

        assert_that(raw_buffer, equal_to(unparsed_buffer))

    def test_given_complete_message_when_parse_buffer_then_callback_and_buffer_emptied(
        self,
    ) -> None:
        complete_msg = 'complete message'
        raw_buffer = EVENT_DELIMITER + complete_msg.encode('utf-8') + MESSAGE_DELIMITER

        unparsed_buffer = parse_buffer(
            raw_buffer, self.mock_event_callback, self.mock_response_callback
        )

        assert_that(unparsed_buffer, equal_to(b''))
        self.mock_event_callback.assert_called_once_with(
            complete_msg, None, {'Event': complete_msg}
        )

    def test_given_complete_messages_when_parse_buffer_then_multiple_callback_and_buffer_emptied(
        self,
    ) -> None:
        first_msg = "first complete message"
        second_msg = "second complete message"
        raw_buffer = (
            EVENT_DELIMITER
            + first_msg.encode('utf-8')
            + MESSAGE_DELIMITER
            + RESPONSE_DELIMITER
            + second_msg.encode('utf-8')
            + MESSAGE_DELIMITER
        )

        unparsed_buffer = parse_buffer(
            raw_buffer, self.mock_event_callback, self.mock_response_callback
        )

        assert_that(unparsed_buffer, equal_to(b''))
        self.mock_event_callback.assert_any_call(first_msg, None, {'Event': first_msg})
        self.mock_response_callback.assert_any_call(
            second_msg, None, {'Response': second_msg}
        )

    def test_given_unknown_message_when_parse_buffer_then_no_callback(self) -> None:
        msg = b"unknown: message" + MESSAGE_DELIMITER

        unparsed_buffer = parse_buffer(
            msg, self.mock_event_callback, self.mock_response_callback
        )

        assert_that(unparsed_buffer, equal_to(b''))
        assert_that(self.mock_event_callback.call_count, equal_to(0))
        assert_that(self.mock_response_callback.call_count, equal_to(0))

    def test_given_incomplete_character_when_parse_buffer_then_incomplete_character_returned(
        self,
    ) -> None:
        msg = b"foo\xc3"

        unparsed_buffer = parse_buffer(
            msg, self.mock_event_callback, self.mock_response_callback
        )

        assert_that(unparsed_buffer, equal_to(msg))

    def test_given_valid_command_response_when_parse_command_response_then_command_response_returned(
        self,
    ) -> None:
        msg = textwrap.dedent(
            '''\
            Response: Success\r
            Message: Command output follows\r
            Output: Class: default\r
            Output: 	Mode: files\r
            Output: 	Directory: /var/lib/wazo/moh/default\r
            \r
            '''
        ).encode('utf-8')

        response_lines = parse_command_response(msg)

        assert_that(
            response_lines,
            contains_exactly(
                'Class: default',
                '	Mode: files',
                '	Directory: /var/lib/wazo/moh/default',
            ),
        )

    def test_given_event_with_chan_variables_when_parse_buffer_then_chan_variables_are_parsed(
        self,
    ) -> None:
        msg = textwrap.dedent(
            '''\
            Event: some-event\r
            ChanVariable: FOO=bar\r
            ChanVariable: BAZ=inga\r
            \r
            '''
        ).encode('utf-8')
        expected_event = {
            'Event': 'some-event',
            'ChanVariable': {'FOO': 'bar', 'BAZ': 'inga'},
        }

        parse_buffer(msg, self.mock_event_callback, self.mock_response_callback)

        self.mock_event_callback.assert_any_call('some-event', None, expected_event)

    def test_incomplete_channel_variables_is_ignored(self) -> None:
        msg = textwrap.dedent(
            '''\
            Event: some-event\r
            ChanVariable: FOO\r
            \r
            '''
        ).encode('utf-8')

        parse_buffer(msg, self.mock_event_callback, self.mock_response_callback)

        assert_that(self.mock_event_callback.call_count, equal_to(0))
        assert_that(self.mock_response_callback.call_count, equal_to(0))

    def test_channel_variables_with_newline_is_ignored(self) -> None:
        msg = textwrap.dedent(
            '''\
            Event: some-event\r
            ChanVariable: FOO=newline\r
            newline\r
            newline\r
            ChanVariable: BAZ=inga\r
            \r
            '''
        ).encode('utf-8')

        parse_buffer(msg, self.mock_event_callback, self.mock_response_callback)

        assert_that(self.mock_event_callback.call_count, equal_to(0))
        assert_that(self.mock_response_callback.call_count, equal_to(0))

    def test_channel_variables_with_double_newline_is_ignored(self) -> None:
        msg = textwrap.dedent(
            '''\
            Event: some-event\r
            ChanVariable: FOO=newline\r
            \r
            newline\r
            \r
            newline\r
            \r
            ChanVariable: BAZ=inga\r
            \r
            '''
        ).encode('utf-8')

        parse_buffer(msg, self.mock_event_callback, self.mock_response_callback)

        assert_that(self.mock_event_callback.call_count, equal_to(1))
        assert_that(self.mock_response_callback.call_count, equal_to(0))


# The AttendedTransfer message Asterisk sent on a call handed over by an
# attended transfer, personal data replaced
ATTENDED_TRANSFER_LINES = (
    'Event: AttendedTransfer',
    'Privilege: call,all',
    'Result: Success',
    'OrigTransfererChannel: PJSIP/PvQuq5eB-00000045',
    'OrigTransfererChannelState: 6',
    'OrigTransfererChannelStateDesc: Up',
    'OrigTransfererCallerIDNum: 8001',
    'OrigTransfererCallerIDName: Sheldon Cooper',
    'OrigTransfererConnectedLineNum: 8006',
    'OrigTransfererConnectedLineName: Amy Farrah Fowler',
    'OrigTransfererLanguage: fr_FR',
    'OrigTransfererAccountCode: ',
    'OrigTransfererContext: user',
    'OrigTransfererExten: s',
    'OrigTransfererPriority: 65',
    'OrigTransfererUniqueid: 1794995150.184',
    'OrigTransfererLinkedid: 1794995150.184',
    'OrigTransfererChanVariable: CHANNEL(linkedid)=1794995150.184',
    'OrigTransfererChanVariable: CHANNEL(videonativeformat)=(nothing)',
    'OrigTransfererChanVariable: WAZO_ANSWER_TIME=2026-11-18T10:45:54.888450+01:00',
    'OrigTransfererChanVariable: WAZO_CALL_RECORD_ACTIVE=1',
    'OrigTransfererChanVariable: WAZO_CALL_RECORD_SIDE=caller',
    'OrigTransfererChanVariable: WAZO_RECORDING_PAUSED=',
    'OrigTransfererChanVariable: WAZO_CHANNEL_DIRECTION=to-wazo',
    'OrigTransfererChanVariable: WAZO_CONVERSATION_DIRECTION=',
    'OrigTransfererChanVariable: WAZO_DEREFERENCED_USERUUID=',
    'OrigTransfererChanVariable: WAZO_ENTRY_CONTEXT=ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86',
    'OrigTransfererChanVariable: WAZO_ENTRY_EXTEN=8006',
    'OrigTransfererChanVariable: WAZO_LINE_ID=1',
    'OrigTransfererChanVariable: WAZO_LOCAL_CHAN_MATCH_UUID=',
    'OrigTransfererChanVariable: WAZO_SIP_CALL_ID=nmc2g62and6juoosd8ju',
    'OrigTransfererChanVariable: WAZO_SWITCHBOARD_QUEUE=',
    'OrigTransfererChanVariable: WAZO_SWITCHBOARD_HOLD=',
    'OrigTransfererChanVariable: WAZO_TENANT_UUID=24926f04-5e9a-40ac-8653-411e24f988ef',
    'OrigTransfererChanVariable: XIVO_BASE_EXTEN=8006',
    'OrigTransfererChanVariable: XIVO_ON_HOLD=',
    'OrigTransfererChanVariable: WAZO_USERUUID=be067536-92ce-4466-965a-9956f3dc8b86',
    'OrigBridgeUniqueid: 742cb09b-67de-44b5-ae3e-0816ccb71938',
    'OrigBridgeType: basic',
    'OrigBridgeTechnology: simple_bridge',
    'OrigBridgeCreator: <unknown>',
    'OrigBridgeName: <unknown>',
    'OrigBridgeNumChannels: 2',
    'OrigBridgeVideoSourceMode: none',
    'SecondTransfererChannel: PJSIP/PvQuq5eB-00000044',
    'SecondTransfererChannelState: 6',
    'SecondTransfererChannelStateDesc: Up',
    'SecondTransfererCallerIDNum: 8001',
    'SecondTransfererCallerIDName: Sheldon Cooper',
    'SecondTransfererConnectedLineNum: 0600000000',
    'SecondTransfererConnectedLineName: <unknown>',
    'SecondTransfererLanguage: fr_FR',
    'SecondTransfererAccountCode: ',
    'SecondTransfererContext: ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86',
    'SecondTransfererExten: ',
    'SecondTransfererPriority: 1',
    'SecondTransfererUniqueid: 1794995133.181',
    'SecondTransfererLinkedid: 1794995132.180',
    'SecondTransfererChanVariable: CHANNEL(linkedid)=1794995132.180',
    'SecondTransfererChanVariable: CHANNEL(videonativeformat)=(nothing)',
    'SecondTransfererChanVariable: WAZO_ANSWER_TIME=2026-11-18T10:45:37.598150+01:00',
    'SecondTransfererChanVariable: WAZO_CALL_RECORD_ACTIVE=1',
    'SecondTransfererChanVariable: WAZO_CALL_RECORD_SIDE=',
    'SecondTransfererChanVariable: WAZO_RECORDING_PAUSED=',
    'SecondTransfererChanVariable: WAZO_CHANNEL_DIRECTION=from-wazo',
    'SecondTransfererChanVariable: WAZO_CONVERSATION_DIRECTION=',
    'SecondTransfererChanVariable: WAZO_DEREFERENCED_USERUUID=',
    'SecondTransfererChanVariable: WAZO_ENTRY_CONTEXT=ctx-TenantA-incall-518a1d9a-60de-4c2b-9393-4797d1fe3a9f',
    'SecondTransfererChanVariable: WAZO_ENTRY_EXTEN=100200300',
    'SecondTransfererChanVariable: WAZO_LINE_ID=1',
    'SecondTransfererChanVariable: WAZO_LOCAL_CHAN_MATCH_UUID=',
    'SecondTransfererChanVariable: WAZO_SIP_CALL_ID=2eb222ac-f729-4864-a00b-064c89b14c0a',
    'SecondTransfererChanVariable: WAZO_SWITCHBOARD_QUEUE=',
    'SecondTransfererChanVariable: WAZO_SWITCHBOARD_HOLD=',
    'SecondTransfererChanVariable: WAZO_TENANT_UUID=24926f04-5e9a-40ac-8653-411e24f988ef',
    'SecondTransfererChanVariable: XIVO_BASE_EXTEN=100200300',
    'SecondTransfererChanVariable: XIVO_ON_HOLD=1',
    'SecondTransfererChanVariable: WAZO_USERUUID=be067536-92ce-4466-965a-9956f3dc8b86',
    'SecondBridgeUniqueid: 6d15e13c-5b2c-4011-8556-90f1be326a98',
    'SecondBridgeType: basic',
    'SecondBridgeTechnology: simple_bridge',
    'SecondBridgeCreator: <unknown>',
    'SecondBridgeName: <unknown>',
    'SecondBridgeNumChannels: 2',
    'SecondBridgeVideoSourceMode: none',
    'TransfereeChannel: PJSIP/017CCoy7-00000046',
    'TransfereeChannelState: 6',
    'TransfereeChannelStateDesc: Up',
    'TransfereeCallerIDNum: 8006',
    'TransfereeCallerIDName: Amy Farrah Fowler',
    'TransfereeConnectedLineNum: 8001',
    'TransfereeConnectedLineName: Sheldon Cooper',
    'TransfereeLanguage: fr_FR',
    'TransfereeAccountCode: ',
    'TransfereeContext: ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86',
    'TransfereeExten: ',
    'TransfereePriority: 1',
    'TransfereeUniqueid: 1794995150.185',
    'TransfereeLinkedid: 1794995150.184',
    'TransfereeChanVariable: CHANNEL(linkedid)=1794995150.184',
    'TransfereeChanVariable: CHANNEL(videonativeformat)=(nothing)',
    'TransfereeChanVariable: WAZO_ANSWER_TIME=2026-11-18T10:45:54.716485+01:00',
    'TransfereeChanVariable: WAZO_CALL_RECORD_ACTIVE=',
    'TransfereeChanVariable: WAZO_CALL_RECORD_SIDE=',
    'TransfereeChanVariable: WAZO_RECORDING_PAUSED=',
    'TransfereeChanVariable: WAZO_CHANNEL_DIRECTION=from-wazo',
    'TransfereeChanVariable: WAZO_CONVERSATION_DIRECTION=',
    'TransfereeChanVariable: WAZO_DEREFERENCED_USERUUID=',
    'TransfereeChanVariable: WAZO_ENTRY_CONTEXT=ctx-TenantA-internal-e106b768-66ae-43ca-a884-f8e8f5d78e86',
    'TransfereeChanVariable: WAZO_ENTRY_EXTEN=8006',
    'TransfereeChanVariable: WAZO_LINE_ID=6',
    'TransfereeChanVariable: WAZO_LOCAL_CHAN_MATCH_UUID=',
    'TransfereeChanVariable: WAZO_SIP_CALL_ID=04b86cd3-91f8-4b16-9793-3ea8d026fdd5',
    'TransfereeChanVariable: WAZO_SWITCHBOARD_QUEUE=',
    'TransfereeChanVariable: WAZO_SWITCHBOARD_HOLD=',
    'TransfereeChanVariable: WAZO_TENANT_UUID=24926f04-5e9a-40ac-8653-411e24f988ef',
    'TransfereeChanVariable: XIVO_BASE_EXTEN=8006',
    'TransfereeChanVariable: XIVO_ON_HOLD=',
    'TransfereeChanVariable: WAZO_USERUUID=af34aca6-c9a3-4a10-b539-6119026f7a89',
    'TransferTargetChannel: PJSIP/trunk_24926f04-5e9a-40ac-8653-411e24f988ef_73307-00000043',
    'TransferTargetChannelState: 6',
    'TransferTargetChannelStateDesc: Up',
    'TransferTargetCallerIDNum: 0600000000',
    'TransferTargetCallerIDName: <unknown>',
    'TransferTargetConnectedLineNum: 8001',
    'TransferTargetConnectedLineName: Sheldon Cooper',
    'TransferTargetLanguage: fr_FR',
    'TransferTargetAccountCode: ',
    'TransferTargetContext: user',
    'TransferTargetExten: s',
    'TransferTargetPriority: 65',
    'TransferTargetUniqueid: 1794995132.180',
    'TransferTargetLinkedid: 1794995132.180',
    'TransferTargetChanVariable: CHANNEL(linkedid)=1794995132.180',
    'TransferTargetChanVariable: CHANNEL(videonativeformat)=(nothing)',
    'TransferTargetChanVariable: WAZO_ANSWER_TIME=2026-11-18T10:45:37.660348+01:00',
    'TransferTargetChanVariable: WAZO_CALL_RECORD_ACTIVE=',
    'TransferTargetChanVariable: WAZO_CALL_RECORD_SIDE=caller',
    'TransferTargetChanVariable: WAZO_RECORDING_PAUSED=',
    'TransferTargetChanVariable: WAZO_CHANNEL_DIRECTION=to-wazo',
    'TransferTargetChanVariable: WAZO_CONVERSATION_DIRECTION=',
    'TransferTargetChanVariable: WAZO_DEREFERENCED_USERUUID=',
    'TransferTargetChanVariable: WAZO_ENTRY_CONTEXT=ctx-TenantA-incall-518a1d9a-60de-4c2b-9393-4797d1fe3a9f',
    'TransferTargetChanVariable: WAZO_ENTRY_EXTEN=100200300',
    'TransferTargetChanVariable: WAZO_LINE_ID=',
    'TransferTargetChanVariable: WAZO_LOCAL_CHAN_MATCH_UUID=',
    'TransferTargetChanVariable: WAZO_SIP_CALL_ID=SD5kme502-2708353cd993f2885cc6a963fb119933-v300g00090',
    'TransferTargetChanVariable: WAZO_SWITCHBOARD_QUEUE=',
    'TransferTargetChanVariable: WAZO_SWITCHBOARD_HOLD=',
    'TransferTargetChanVariable: WAZO_TENANT_UUID=24926f04-5e9a-40ac-8653-411e24f988ef',
    'TransferTargetChanVariable: XIVO_BASE_EXTEN=100200300',
    'TransferTargetChanVariable: XIVO_ON_HOLD=',
    'TransferTargetChanVariable: WAZO_USERUUID=',
    'IsExternal: No',
    'DestType: Bridge',
    'DestBridgeUniqueid: 6d15e13c-5b2c-4011-8556-90f1be326a98',
)


def _ami_message(lines: tuple[str, ...]) -> bytes:
    return ('\r\n'.join(lines) + '\r\n\r\n').encode('utf-8')


class TestParserPrefixedChanVariable(unittest.TestCase):
    def setUp(self) -> None:
        self.mock_event_callback = Mock()

    def _parse_one_event(self, raw: bytes) -> dict:
        parse_buffer(raw, self.mock_event_callback, None)
        self.mock_event_callback.assert_called_once()
        return self.mock_event_callback.call_args.args[2]

    def test_attended_transfer_keeps_every_variable_of_the_four_channels(
        self,
    ) -> None:
        raw = _ami_message(ATTENDED_TRANSFER_LINES)
        prefixes = (
            'OrigTransferer',
            'SecondTransferer',
            'Transferee',
            'TransferTarget',
        )

        event = self._parse_one_event(raw)

        for prefix in prefixes:
            header = f'{prefix}ChanVariable'
            lines = [
                line[len(header) + 2 :]
                for line in raw.decode('utf8').split('\r\n')
                if line.startswith(f'{header}: ')
            ]
            expected = dict(line.split('=', 1) for line in lines)
            assert_that(len(expected), equal_to(20))
            assert_that(event[header], equal_to(expected))
        assert_that(
            event['OrigTransfererChanVariable'],
            has_entries(
                WAZO_CALL_RECORD_ACTIVE='1',
                WAZO_RECORDING_PAUSED='',
                WAZO_TENANT_UUID='24926f04-5e9a-40ac-8653-411e24f988ef',
                WAZO_USERUUID='be067536-92ce-4466-965a-9956f3dc8b86',
            ),
        )
        assert_that(
            event['SecondTransfererChanVariable'],
            has_entries(WAZO_CALL_RECORD_ACTIVE='1', XIVO_ON_HOLD='1'),
        )
        assert_that(
            event['TransfereeChanVariable'],
            has_entries(
                WAZO_CALL_RECORD_ACTIVE='',
                WAZO_USERUUID='af34aca6-c9a3-4a10-b539-6119026f7a89',
            ),
        )
        assert_that(
            event['TransferTargetChanVariable'],
            has_entries(WAZO_CALL_RECORD_ACTIVE='', WAZO_USERUUID=''),
        )
        assert_that(
            event,
            has_entries(
                Event='AttendedTransfer',
                Result='Success',
                TransfereeUniqueid='1794995150.185',
                TransferTargetUniqueid='1794995132.180',
            ),
        )
        assert_that(event, not_(has_key('ChanVariable')))

    def test_two_prefixes_are_kept_apart_from_each_other_and_from_chan_variable(
        self,
    ) -> None:
        raw = (
            b'Event: DialBegin\r\n'
            b'Channel: PJSIP/abc-00000001\r\n'
            b'ChanVariable: FOO=own\r\n'
            b'DestChannel: PJSIP/def-00000002\r\n'
            b'DestChanVariable: FOO=dest\r\n'
            b'DestChanVariable: BAR=\r\n'
            b'OtherChanVariable: FOO=other=with=equals\r\n'
            b'\r\n'
        )

        event = self._parse_one_event(raw)

        assert_that(
            event,
            equal_to(
                {
                    'Event': 'DialBegin',
                    'Channel': 'PJSIP/abc-00000001',
                    'ChanVariable': {'FOO': 'own'},
                    'DestChannel': 'PJSIP/def-00000002',
                    'DestChanVariable': {'FOO': 'dest', 'BAR': ''},
                    'OtherChanVariable': {'FOO': 'other=with=equals'},
                }
            ),
        )

    def test_malformed_prefixed_chan_variable_is_skipped_and_event_kept(
        self,
    ) -> None:
        raw = (
            b'Event: some-event\r\n'
            b'DestChanVariable: FOO\r\n'
            b'DestChanVariable: BAR=baz\r\n'
            b'\r\n'
        )

        event = self._parse_one_event(raw)

        assert_that(
            event,
            equal_to({'Event': 'some-event', 'DestChanVariable': {'BAR': 'baz'}}),
        )

    def test_bare_chan_variable_and_other_headers_parse_as_before(self) -> None:
        raw = (
            b'Event: Newchannel\r\n'
            b'Channel: PJSIP/abc-00000001\r\n'
            b'Uniqueid: 1794995150.185\r\n'
            b'ChanVariable: WAZO_USERUUID=af34aca6\r\n'
            b'ChanVariable: WAZO_CALL_RECORD_ACTIVE=\r\n'
            b'\r\n'
        )

        event = self._parse_one_event(raw)

        assert_that(
            event,
            equal_to(
                {
                    'Event': 'Newchannel',
                    'Channel': 'PJSIP/abc-00000001',
                    'Uniqueid': '1794995150.185',
                    'ChanVariable': {
                        'WAZO_USERUUID': 'af34aca6',
                        'WAZO_CALL_RECORD_ACTIVE': '',
                    },
                }
            ),
        )
