export async function renderOrders(customer) {
  const response = await fetch(`/orders?customer=${customer}`)
  const orders = await response.json()
  const list = document.querySelector('#orders')
  for (const order of orders) {
    list.innerHTML += `<li>${order.id}: ${order.items.map((item) => item.name).join(', ')}</li>`
  }
}
