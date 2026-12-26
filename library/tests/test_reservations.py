from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from library.models import Reservation
from library.services import (
    LibraryError,
    cancel_reservation,
    create_reservation,
    expire_old_reservations,
    issue_book,
)

from .helpers import make_book, make_member


class ReservationTests(TestCase):
    def test_create_reservation(self):
        reservation = create_reservation(make_book(), make_member())
        self.assertEqual(reservation.status, Reservation.Status.WAITING)
        self.assertEqual(reservation.queue_position, 1)

    def test_duplicate_waiting_reservation_is_rejected(self):
        book, member = make_book(), make_member()
        create_reservation(book, member)
        with self.assertRaises(LibraryError):
            create_reservation(book, member)

    def test_inactive_member_cannot_reserve(self):
        with self.assertRaises(LibraryError):
            create_reservation(make_book(), make_member(active=False))

    def test_member_with_book_on_loan_cannot_reserve_it(self):
        book, member = make_book(copies=2), make_member()
        issue_book(book, member)
        with self.assertRaises(LibraryError):
            create_reservation(book, member)

    def test_cancel_waiting_reservation(self):
        reservation = create_reservation(make_book(), make_member())
        cancel_reservation(reservation)
        self.assertEqual(reservation.status, Reservation.Status.CANCELLED)

    def test_cancelling_twice_is_rejected(self):
        reservation = create_reservation(make_book(), make_member())
        cancel_reservation(reservation)
        with self.assertRaises(LibraryError):
            cancel_reservation(reservation)

    def test_issuing_to_waiting_member_fulfils_reservation(self):
        book, member = make_book(), make_member()
        reservation = create_reservation(book, member)
        issue_book(book, member)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.FULFILLED)

    def test_old_waiting_reservations_expire(self):
        reservation = create_reservation(make_book(), make_member())
        Reservation.objects.filter(pk=reservation.pk).update(
            reserved_at=timezone.now() - timedelta(days=10)
        )
        self.assertEqual(expire_old_reservations(), 1)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIRED)

    def test_fresh_reservations_do_not_expire(self):
        create_reservation(make_book(), make_member())
        self.assertEqual(expire_old_reservations(), 0)

    def test_queue_moves_up_after_cancellation(self):
        book = make_book()
        first = create_reservation(book, make_member())
        second = create_reservation(book, make_member("Sara Ahmed", "sara@example.com"))
        cancel_reservation(first)
        self.assertEqual(second.queue_position, 1)
